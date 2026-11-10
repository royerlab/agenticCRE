"""Figure 1, panel c -- one run, from request to live embryo.

A full-width chain of four handoffs across the top, then three columns under it that share
a top line and a bottom line: the design plot, the wet-lab schematic, the embryos.  A tag
names each block and reading them is the chain: designed, predicted, built, imaged.

What 2026-11-09 changed
-----------------------
Four changes, all the author's, from the Illustrator composite and three requests made on
2026-11-09.

1. **The art is embedded at its own resolution.**  "the cartoons of zebrafish is
   pixelated! could you retrieve the high-res versions from the archived cartoons ... It
   should be close to 'vectorized'."  No vector copy of the embryos exists: they are the
   BioRender rasters of the concept cartoon (839 x 822 px for the blastula, 552 x 1495
   for the larva).  They were pixelated because every glyph went through
   ``imshow(interpolation="lanczos")``, which matplotlib resamples to 300 ppi in the PDF,
   so the blastula went in 138 px across.  See :data:`EMBED_PPI`.
2. **The heatmap's key is above it, and the heatmap is on the arrows' line.**  See
   :data:`HEAT_KEY_ON_TOP`.
3. **Panel c keeps only its legends.**  "too verbose, reduce the text as much as
   possible, as we can explain them in the captions, and keep only the bare minimum of
   the legends ... remove all the headlines".  The four block tags, the key's count line,
   the axis footnote, the shipped-list header and status, the mosaic line, the plate
   caveat and the control's note leave the panel; every string is kept verbatim for the
   legend draft.  See :data:`TAGS`.
4. **The author's own Illustrator edits are carried into the build**, so the panel can be
   placed again without redoing them: the design names in the plot, the one label on the
   natural windows' front, no dashed yolk rings, and every string in the Light cut.  See
   :data:`AUTHOR_LABELS` and :data:`LIGHT_ONLY`.

What round 20 changed, and why
------------------------------
Three changes, all of them the author's own, from direct feedback on the round-19 render.

**1. Every run card names its sub-agent.**  "make it explicit on how each subagent is
doing - like Biologist (icon), AI/ML Scientist, and Comp Biologist, as well as the
orchestrator agent."  Each card now carries the role's name, its turn count and the
author's own face for that role, keyed to that role's :data:`agstyle.AGENT_INK`.  Round 19
set the role in grey under the handoff; the role is the first line now and the handoff the
second, so a card reads who, then what.  :func:`role_icon` cuts the face out of the
author's own panel b card at build time and measures the crop rather than typing it.

**2. The one-dimensional log-gap plot became a two-dimensional scatter.**  "the 1D log-gap
plot is pretty misleading as it takes up a huge space under the left bottom, whereas it
does not convey much information... I think the 2D scatter plot of specificity versus
predicted activity (target) is better plot to assess the pareto front."

That is right, and the projection it names is why.  The log gap is a ratio of two
predictions, so a molecule could reach a high one by raising the target or by dropping the
background, and a plot of the ratio alone cannot tell a reader which happened.  On two
axes it can: see "What the plot argues" below.  The move also freed 27 mm of panel width,
which went to the wet-lab column and to the image block.

**3. The wet-lab schematic is back.**  "I kinda miss the old images for wet lab validation
schema/cartoon, so wonder if it would make sense to bring it back?"  It stands between the
design plot and the microscopy, so the panel reads design -> construct -> embryo, which is
the sequence the author named.  :func:`draw_wetlab` places the author's own reporter
construct and the author's own four cell types with the target ringed, and says why the
author's whole block could not be placed at the size this column allows.

What round 22 changed
---------------------
Five changes, all of them from the round-21 review, and each one is argued where it is
made.

1. **The two Pareto fronts are two entries in the key.**  The staircase is the front of
   the twenty windows; the arc is the front of all twenty-five points, which is one
   molecule.  See :data:`BASE_NAME` and :func:`draw_key`.
2. **The five round-1 connectors are gone**, because a line that promises a pairing a
   reader cannot follow is worse than no line.  The gain it carried is asserted instead,
   per molecule, and the starts are measured against the window cloud and printed.  See
   the note above :data:`BASE_MS`.
3. **The wet-lab column is a chain**: the shipped designs, an arrow onto the element
   block, the construct with its three parts named from ``methods.tex``, an arrow, the
   cell types, the injection, and an arrow in the gutter into the plate.  See
   :func:`draw_wetlab`.
4. **The yolk is named on all three tiles** and its line is set in the block's own ink.
   See :data:`MICRO_YOLK`.
5. **Two run cards say what their role decided**: the AI/ML card names the objective the
   hundred rounds maximised, in the y axis's own word for it, and the comp biologist's
   card says that it blocked the first version of the molecule that shipped.  See
   :data:`RUN`.

**What change 1 cost, and what paid for it.**  ``ACCENT`` is ``AGENT["aiml"]``: the same
ink.  Rounds 4 to 19 spent that ink inside this panel on "the run shipped this design" and
then on "this construct reached an embryo", so naming the AI/ML Research Scientist in its
own colour would have printed blue beside a role name and blue beside a construct name on
one page, with two meanings.  The accent is gone from this panel.  What marks the two
constructs that reached an embryo is tone and weight -- ``STRUCT["text"]`` at grey 35
against ``GREY["mid"]`` at 140 -- which is a 105-level separation where the accent gave
31, and a greyscale press keeps it by construction.  :func:`_assert_colour_meanings`
checks all of it on the finished figure.

What round 25 changed
---------------------
Seven changes, all from the round-24 review, and each is argued where it is made.

1. **No arrow crosses the plot.**  The band from the round-1 centroid to the round-100
   centroid is gone: the review read it as a trajectory out of the natural-window cloud,
   which is a reading the panel cannot allow and a drawing cannot refuse.  The gain it
   stated is still asserted per molecule and printed.  See :data:`TRACE_NAME`.
2. **The two populations separate by ink.**  A round-1 cross is grey 110, the designs'
   own ink; a natural window stays grey 140 and gains stroke.  See :data:`ROUND1_INK`.
3. **The Pareto statement is a label, not a mark.**  Three reviews called the arc too
   small; it could not grow, because 2.2 mm of page lies between its disc and the right
   spine.  The words stand on that disc now and the key is three lines.  See
   :data:`FRONT_NAME`.
4. **Both spines carry an arrowhead**, which is where "up and to the right is better"
   goes once no mark inside the data may say it.  See :data:`SPINE_TIP_MS`.
5. **The biologist's card names the three seed genes**, so a reader can learn which seed
   produced C02, and the comp biologist's card names the strip above it as a CisBP motif
   scan.  Both are checked against the session tree.  See :data:`RUN`.
6. **The AI/ML heat map is 19 per cent larger**, because its box grew to the height at
   which the author's own glyph becomes width-bound.  See :data:`CARD_GLYPH_H`.
7. **The control row says "unscored"** and not "fails the rule", which the review asked
   for and the data do not support.  See :data:`CONTROL_NOTE`.

What round 27 changed
---------------------
One change, from the round-26 review, and it is a swap rather than an addition: the panel
is at 118 words of a 118-word budget and the swap costs one of them.

**The word "Pareto" moved to the only front the plot draws.**  The review: "the label
'Pareto front, 1/25' identifies a single dominating point, not a visible
activity-specificity trade-off.  The only drawn frontier belongs to the natural windows."
Both halves are right.  The staircase through the twenty windows is a front with three
corners and a real trade-off in it, and it was labelled "their front"; the single
undominated design was labelled with the word "Pareto" and a fraction, 40 mm away from
the staircase, which left a reader looking for a set that has one member.  The staircase
now says :data:`FRONT_BASE_NAME` and the disc says :data:`FRONT_NAME`, which is a
dominance statement and is checked as the strict one it reads as: that molecule's T and
its log gap are each greater than those of every one of the other 24 points, so a tie
fails the build.

What this round did NOT change, and why
---------------------------------------
* **The control's name line still says "unscored" and not "fails the off-target rule".**
  The round-26 review asked for the second, as rounds 24 and 25 did.  It would be a false
  statement: the control arm is a *tbxta* control ELEMENT on its own promoter, no oracle
  in this work scored it, and the molecule that does fail the rule is ``C01``, a
  different sequence.  See :data:`CONTROL_NOTE` for the Methods sentence behind this.
* **The scatter keeps its height.**  Three reviews have called the white between the two
  populations recoverable space.  It is the result -- every design stands clear of every
  natural window on both axes at once -- and :func:`main` prints the measurement that
  bounds the squeeze: at most 22 per cent before the two top discs touch the 0.25 mm
  white floor, with nothing in the left column to put in the space that would free and a
  bottom edge that has to meet the image grid's.
* **The author's heat map and motif track carry no axes.**  The review asked for a
  position axis and a motif key on both.  They are the author's own cartoons of a method,
  not plots of this run's data, and the author's judgement on this strip is "the cartoon
  above is good".  Each one is named by the card line under it: "ISM: Δ specificity per
  base" and "v2 CisBP drivers foxo4, sox19b".

What the plot argues, and the marks that carry it
-------------------------------------------------
x is T, the predicted activity in the target cell type.  y is the canonical log gap at
eps = 0.1, recomputed from T and B by the repository's own :func:`canonical_log_gap`.
Neither CSV's own ``log_gap`` column is read for a drawn value: ``notochord_ranked.csv``
carries the eps = 0 re-score and the paper reports eps = 0.1.

**The twenty natural windows trade one axis against the other.**  Their own Pareto front is
three windows -- col2a1b, col2a1a, ihhb -- and across those three T rises from 0.287 to
0.502 while the log gap falls from 0.484 to 0.247.  A natural notochord window buys
activity with specificity.  :func:`draw_scatter` asserts that the front is at least two
points and that it runs the way a trade-off runs, so a build in which the trade-off has
gone fails rather than drawing a staircase that is not one.  The staircase is named for
the population it belongs to -- ``natural-window front`` -- and that is round 22's change:
it shared the name ``Pareto front`` with the arc through round 21, and one name over two
marks said the two fronts were one front, which the data refuse.

**Every design stands beyond that front on both axes at once.**  That is the panel's claim
and the one-dimensional plot could not make it: the designs do not reach a higher gap by
giving up activity, they reach it at two to four times the activity of the best natural
window.

**The front over all 25 points is one molecule.**  ``ISM_random_seed_42`` is at least as
good as every other point on both axes.  A staircase with one corner is not a drawing
anyone reads as a front, and the mark that stood in its place -- a ring, then an arc --
could not be drawn large enough to find, because 2.2 mm of page lies between that disc
and the right spine.  So the statement is two words on the disc's own baseline, with a
0.7 mm leader down to the disc, because the molecule beside it prints 0.31 mm away and a
label that could be read onto either disc is not a direct label.
:func:`draw_scatter` asserts the front is exactly one point and that it is that molecule,
so a changed CSV fails the build rather than leaving a label on a stale claim.

**Round 1 of every optimisation starts where the natural windows are.**  Five crosses at
grey 110 against the windows' grey 140, and no connector: round 22 cut the five
hairlines, because the round-21 review could not trace one of them through the crowd of
crosses they ended in and the short names that would have labelled the crosses are names
the panel does not otherwise use.  Round 25 cut the one line that was left, the band
between the two centroids, because the round-24 review read it as a trajectory out of the
window cloud.  What the crosses carry is a population statement.  All five starts sit in T 0.115 to 0.440, which
is inside the windows' own T range, and four of the five sit inside the windows' gap range
as well; C01 starts 0.053 of log gap above the highest window, which the build measures and
prints per molecule rather than rounding off into "inside the cloud".  What IS asserted is
the gain: every molecule is higher on BOTH axes at round 100 than at round 1.  Round 0 is
not recoverable: no file records the start sequence's T and B.

**The fill of every mark is the off-target audit, and nothing else.**  A mark is open when
the molecule's worst background cell type reaches half its target activity, which is
``passes_50pct`` in ``notochord_ranked.csv`` and ``passes_50pct_rule`` in the re-scored
windows.  :func:`_assert_open_means_fail` proves the two are the same rule on every build,
so the one printed line decodes C01's open disc and all twenty open rings at once.

**The tone of a disc and of its name is whether the construct reached an embryo.**  Two
designs did; the same two names stand over the two photographs, read from one ``DESIGN``
entry so they cannot drift apart.

**The twenty windows are a reference, not the designs' seeds.**  They are the
notochord-16hpf retrieval, re-scored on this run's own scaffold and oracle checkpoint in
the designs' own SLURM job.  :func:`load_endogenous` draws nothing unless the scaffold
string, the oracle checkpoint and the job id all match the designs' own re-scored file.
The committed values in ``analysis/notochord-16hpf/sequences/ranked_candidates.csv`` are
still refused: that is job 34656296 at the chr4 MHB locus, its activity scale is ten times
this one's, and its own README says "Do not compare across scaffolds".

Load-bearing facts, and where each one is read at build time
------------------------------------------------------------
* Turn counts 44 / 61 / 162 / 62 come from ``cost_breakdown.json`` of the job-34667012
  session.  That file's own ``attribution_note`` marks the per-role *cost* as estimated, so
  no cost is drawn.  The turn counts are not estimated.
* Role names come from ``agstyle.NAME`` through the same one-line ``LABEL`` dict that
  ``panel_fig1a.py`` and ``panel_fig1b.py`` build, so one role has one name across the
  figure, and the role colours are ``agstyle.AGENT_INK``, which is the mapping panel a and
  panel b set.
* A role's result line states one fact that nothing else in the panel states:
    orchestrator  the goal's cell type, from ``biologist_report.json`` meta.
    biologist     the seed strategy, which is where the three C rows' seed is named.
    AI/ML         the round count and the OBJECTIVE those rounds maximised, from the
                  optimiser's own ``input.json`` (``objective_mode: log_gap``), named in
                  the word the y axis under the card uses for that quantity.  The element
                  length moved to the wet-lab column, where it labels the part of the
                  reporter construct that is the element.
    comp biol     its own motif scan of the shipped noto-seeded molecule -- 60 CisBP hits,
                  the entry in ``interpretation_report.json`` whose ``method_used`` is
                  ``genuine_cisbp_pwm_scan`` -- and the decision that followed from the
                  same role: it blocked v1 of that molecule as unsynthesizable, and v2 is
                  what shipped and reached an embryo.
  The spec asked for "70 motif hits, 15 TFs" on that row.  No design the run shipped has 70
  hits.  Seventy is three *endogenous* windows, C03_foxa2, C08_sox9a and C12_col11a1b, and
  :func:`verify_run_facts` names all three so the conflation cannot come back.
* The six design rows are read from ``notochord_ranked.csv`` every build.  The panel
  asserts the three leads by identity and by value, so a changed CSV fails the build rather
  than printing a stale number.
* The y axis is the **canonical log gap at eps = 0.1**, and its label is the arithmetic:
  ``ln(T+0.1) - ln(mean B+0.1)``.  Every drawn value is the return of
  :func:`agenticcre.sdk.tools.decima_tools.canonical_log_gap` at its default epsilon, whose
  docstring calls it "the quantity the optimizer maximises, the quantity the Pareto ranker
  sorts on, and the quantity the paper reports".  That function refuses eps <= 0, so the
  eps = 0 axis an earlier round drew could not be produced by the repository's own
  definition at all.  The epsilon changes the numbers and no conclusion: the top molecule
  reads 1.4038 where it read 1.7247, the five distinct molecules keep their order exactly,
  and the margin between the top two grows from 0.0083 to 0.0195.
  :func:`_assert_canonical_epsilon` checks all three on every build, and
  :func:`reconcile_rescored` checks each drawn value against the re-scoring job's own
  column, which is a second scoring of one quantity.
* Round 1 of each optimization is read from the per-molecule ``*_ism.csv`` written by the
  run, and both its T and its gap are drawn.
* The microscopy is the author's own six micrographs, lifted out of the author's
  hand-assembled Figure 1 and drawn exactly as they come out of that file.  The AI mock-ups
  under ``figures/Fig_lab_validation/imagegen/`` must never appear in a published figure,
  and :func:`_assert_real_micro` fails the build if that string reaches any path or any
  path constant of this module.
* Every cartoon is the author's own cut of the old figure, verified by SHA-256 against
  ``cartoons/manifest.json`` before a pixel is rendered: see :func:`load_cartoon`.  That
  covers the four stage glyphs, the three "feeds into" arrows, the four role faces and the
  two wet-lab pieces.
* Scale: the bar is re-derived on every build from the author's own figure -- the bar's
  drawn length in page points, its own label, and the placement of the frames it lies over
  -- so a re-exported figure moves the panel's bar with it or fails the build.  Which tile
  the bar stands on is a measurement and not a choice: :func:`scalebar` takes the first
  merge tile whose lower-right corner holds no pixel darker than :data:`BAR_FIELD_FLOOR`.

How the six tiles are displayed, and why
----------------------------------------
1. **As acquired.**  Every tile is drawn with ``imshow`` at its own pixels and its own
   values.  There is no floor, no ceiling, no gamma, no inversion, no crop and no channel
   arithmetic, and :func:`_assert_as_acquired` checks on every build that what reaches the
   axes is element-for-element the file on disk, whose digest is in turn checked against
   the manifest.

   What that keeps is the thing a per-tile stretch destroys.  The raw 99.5th percentile of
   green runs 0.871 for the control, 0.310 for C02 and 0.137 for random start 42: a real
   six-fold spread, which a per-tile percentile stretch sets to 1.00 by construction.

2. **The caveat stands above the grid.**  Three units of fluorescence side by side invite a
   comparison of brightness; the three acquisitions are not exposure-matched, gamma was
   active on both rigs and no reporter-free specimen was imaged, so no calibrated
   comparison is available.  It is the first line of the block and it says what to read as
   well as what not to: compare pattern, not brightness.

3. **No crop, and the refusal is measured.**  :func:`measure_crop_refusal` measures what a
   common crop box would cost on every build: one box common to all three frames keeps 42
   per cent of the control's bright pixels, 42 per cent of C02's and 76 per cent of random
   start 42's, because the three embryos differ in posture.  A selection that falls
   differently on the three units being compared is a thumb on the scale.

4. **The control is drawn, and what separates it is on its own row.**  ``methods.tex``
   refuses the comparison between the control and design arms.  That is a reason to qualify
   the control on the page, not to drop it: the control's name line carries "different
   element and promoter", and :func:`verify_imaging_facts` reads both the refusal and the
   plasmid order out of Methods on every build.

5. **The yolk is marked and the notochord is not.**  Nothing in the repository records
   where the notochord lies in these frames, and the only candidate source for the position
   is the fluorescence an arrowhead would then point at, which is the claim under test.
   The yolk is a different case: it is found in the BRIGHTFIELD, where no reporter signal
   exists, as the centre of the largest circle that fits inside the specimen.  See
   :func:`yolk_anchor` and :data:`MICRO_YOLK`.

Deliberate departures from the draft spec, each forced by the data
------------------------------------------------------------------
1. The microscopy shows three validation units and the plot five designs.  C03 was shipped
   and was not imaged, and the control is not a design at all: ``methods.tex`` orders seven
   plasmids, five carrying a designed element and two carrying a *tbxta* control element.
   The micrograph manifest's own ``construct`` field reads ``ISM_NOTO16_C01_tbxta`` for the
   control row and flags itself as a reading; that reading conflates the control element
   with the ISM design seeded from a tbxta window, which is the C01 point of the plot.  The
   panel prints the manifest's ``role`` and the gene in its own recorded label, binds the
   control to no point of the plot, and :func:`load_micro` asserts the role, the gene and
   the inference flag.
2. **The two seed rows are named for the seed, not for the sequence.**  An earlier round
   called them "random 42" and "random 1337", which put a point called "random" at the top
   of the plot and inverted the panel's own message.  Both are agent designs whose ISM
   optimisation started from a random sequence.
3. **The wet-lab block is recomposed from two of the author's pieces, not placed whole.**
   ``wetlab_block_full`` is 136 x 67 pt and sets its own two lines at about 5 pt; in the
   24 mm column this layout allows, that type falls to about 2 pt.  The two pieces that
   carry no type are placed instead and their lines are set here at :data:`READ`.  Nothing
   normalises the opacity contrast the guide asks to be kept.

Caption must carry
------------------
The comp biologist's result line: in round 1 it flagged a 13-bp poly-T homopolymer in
``ISM_NOTO16_C02_noto`` as unsynthesizable, which is the one blocking issue of the run and
what drove the revise loop panel a draws.  ``ISM_NOTO16_C02_noto_v2`` is the redesign, and
it is the molecule plotted here and imaged in the grid.

**The caption must say which three designs the run shipped**, because the panel draws no
shipping: ``ISM_random_seed_42``, ``ISM_NOTO16_C02_noto_v2`` and ``ISM_NOTO16_C03_foxa2``,
of which C03 reached no embryo.  The caption should also say that the 50 per cent rule the
open marks carry is the shipping rule, which is the one thing the mark cannot say for
itself.

**The ranked table holds six rows and the plot draws five**, because ``ISM_random_seed_777``
is byte-identical to ``ISM_random_seed_42``: the generator's seed is hardcoded.  Round 19
printed that arithmetic on the panel, where it answered a review that had counted five
ROWS and expected six; there are no rows now and a reader counting discs counts the five
the key names, so it is a caption fact.  :func:`draw_key` still asserts it every build.

**The caption must say "n = 1 per point; two deterministic greedy searches, no
replicate"**, and give 1.3841 and 1.4038 to four places.  It is the sentence the panel
cannot draw and the reason those two numbers may not be read as a rank: 0.0195 of log gap
separates them, the effective n of the random control is 1, and the one genuine second
random draw, ``ISM_random_seed_1337``, sits lowest of the five.

The seed strategy.  Three points are ISM optimisations of the biologist's own TSS-proximal
candidates and two started from a random sequence, which the run strip's biologist line and
the two point labels are the panel's only statement of.  The caption should name the seed
of each of the five.

The twenty windows: TSS-proximal windows from fifteen genes, five genes contributing two
windows each, re-scored on this run's scaffold and oracle checkpoint in SLURM job 37567063,
the same job that re-scored the designs.  They are the notochord-16hpf retrieval and not
this session's own fifteen candidates, so they are a population of natural windows to beat
and not the designs' seeds.  Every one of the twenty fails the 50 per cent rule.

Tol2 F0 mosaics, 48-53 hpf.  **n per construct is not recorded** -- not embryos, not
injections -- and ``methods.tex`` does not hold it, so the panel prints nothing rather than
a guess and the caption has to say that it is unrecorded.

The axes.  **The caption must carry the two track counts**: T is the predicted
notochord-at-16-hpf activity on **one** DanioDecima Zebrahub task head, and B is the **mean
over the 24** background cell types at the same stage.  The open/filled rule beside the
plot is a different statistic of the same 24 -- the single worst background track -- and the
caption should say so.  It is the optimizer's own objective; the eps = 0 values that appear
in Methods are a post-hoc re-score of it.

The wet-lab block is a schematic of the assay and not a result.  The ringed cell type is the
one the design targets and the three faded blobs are the ones it is meant not to drive;
nothing in that drawing is a measurement.

All six image tiles are the same frames of one size, drawn at one width, so the single
500 um bar is a length for every one of them: **the caption must say "one magnification,
all six tiles"**.  It stands in the empty field at the lower right of the control's merge
tile, and in no mNeonGreen tile, where a black bar would be invisible and a white one would
be the brightest object in a frame whose subject is what glows.

**The caption must give the orientation**: head left, dorsal up, in all six tiles.  No mark
on the panel names the notochord.

The yolk is on the panel, as a ring on each mNeonGreen tile and a line over the grid that
says its interior carries diffuse green and no reporter expression.  ROUND 28 TOOK THE
WORD "autofluorescence" OFF BOTH THE PANEL AND THIS GUIDANCE: it names a mechanism, no
reporter-free specimen was ever imaged in this work, and the bench record calls it "most
likely" and leaves it open.  The caption may give the stage -- these are 2 dpf animals --
and should repeat that the ring is a measured anchor circle inside the yolk and not its
outline, which is the one thing a reader could otherwise read into it.

**The caption must carry the display method and the refusal.**  Every tile is the author's
own file drawn as acquired, with no per-tile scaling, so what a reader may read off the
grid is pattern and not brightness.  Fluorescence brightness is not comparable between the
three units, because gamma correction was active on both rigs and no reporter-free specimen
was imaged, and **no specificity measurement exists**: ``08_specificity.py`` returned
REFUSED on all 23 imaged series.  The caption must say that no specificity number is
reported and why.  The three embryos are not registered to each other and are not cropped
to a common anatomical region.

**The caption must say what the control is.**  The first row is a *tbxta* control element
driving mNeonGreen, which is one of the two control plasmids of the GenScript order, not
one of the five designed plasmids and not the ISM design ``ISM_NOTO16_C01_tbxta`` that the
plot's C01 point carries.  ``methods.tex``: "We draw no comparison between the control and
design arms, which differ in element species, element length and promoter architecture, and
which Tol2 separates further by integration site and copy number."
"""
from __future__ import annotations

import csv
import math
import os
import sys

#: The harness resolves its own location, so a build run from a git worktree reads
#: that worktree's assets and writes that worktree's figures. Before 2026-10-30 these
#: were absolute paths into the main checkout, so every worktree build silently wrote
#: into it and `assemble.py` could compose a panel another branch had just rebuilt.
_HERE = os.path.dirname(os.path.abspath(__file__))      # .../manuscript-figs/harness
_MFIGS = os.path.dirname(_HERE)                         # .../manuscript-figs
sys.path.insert(0, _HERE)
sys.path.insert(0, "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/src")

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects
import matplotlib.patches
import matplotlib.transforms
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np

from agstyle import (ACCENT, AGENT, AGENT_INK, BODY, EMPH_CHAIN, FONT_CHAIN, GREY, MM,
                     FIG1_LABEL, NAME, SMALL, STRUCT, TINY, apply, ax_at, panel_letter,
                     save_all, tidy, width_in)
from provenance import Provenance

#: The size of every string a reader has to read in this panel, in points.
#:
#: ``agstyle`` sets BODY 8 for a title or an axis label and SMALL 6 for everything under
#: it, and round 18 set this panel's labels, tick labels, axis label and image headings at
#: SMALL.  The round-18 review measured the result at 170 mm: "most role descriptions,
#: specimen labels, plot annotations, and the scale label are approximately 5-6 pt", and
#: asked for 7 to 8.  READ is that size.  It sits between the two sizes agstyle names,
#: and it is declared here rather than in agstyle because it is this panel's answer to a
#: measured finding about this panel, not a change to the figure's type scale.
#:
#: What it costs is width and height, and both were paid for: the run strip became a
#: full-width band so a card line has 37 mm rather than 29, and the panel is 19 mm taller.
READ = 7

#: The repository's one definition of the quantity this panel's axis carries.  Its
#: docstring: "the quantity the optimizer maximises, the quantity the Pareto ranker sorts
#: on, and the quantity the paper reports".  It refuses epsilon <= 0, so the panel cannot
#: draw the eps = 0 re-score through it, which is the whole reason the axis moved.
from agenticcre.sdk.tools.decima_tools import LOG_GAP_EPSILON, canonical_log_gap

apply()

# --------------------------------------------------------------------------- paths
AGENTICCRE = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
MANUSCRIPT = "/hpc/projects/data.science/yangjoon.kim/github_repos/manuscript-agentic-reg-seq-design"

CSV_DESIGNS = f"{AGENTICCRE}/analysis/scaffold-campaigns/sequences/notochord_ranked.csv"
#: The re-scoring job that put the natural windows on this panel's own axis.  Both files
#: carry one scaffold string, one oracle checkpoint and one SLURM job id, and the build
#: refuses to draw the band unless all three agree between them.
CSV_ENDO = f"{AGENTICCRE}/analysis/manuscript-figs/data/endogenous_rescored_piglet14a.csv"
CSV_RESCORED = f"{AGENTICCRE}/analysis/manuscript-figs/data/designs_rescored_piglet14a.csv"
#: The author's own micrographs, lifted out of the author's hand-assembled Figure 1 and put
#: on the page exactly as they come out of that file.  ``manifest.json`` records each
#: image's construct, channel, grid cell, pixel size and SHA-256, and records that the
#: extraction applied no colour conversion, no inversion, no rescaling, no gamma, no
#: per-tile stretch, no cropping and no downsampling.  :func:`load_micro` re-computes every
#: digest before it draws anything, so a file that was touched fails the build.
MICRO_DIR = f"{AGENTICCRE}/analysis/manuscript-figs/assets/micrographs"
MICRO_MANIFEST = f"{MICRO_DIR}/manifest.json"
#: The author's own cartoon glyphs, cut out of the author's hand-assembled Figure 1 as
#: rectangular clips of the source page, so the art is the author's and unredrawn.
#: ``manifest.json`` records each clip's crop box, page size, SHA-256 and whether it is
#: pure vector; :func:`load_cartoon` re-computes the digest before it draws anything.
#:
#: ``assets/CARTOON_GUIDE.md`` does not exist in this tree, so its section "If you are
#: building panel c" could not be read.  What the glyphs are and how to place them is taken
#: from ``assets/README.md`` and from ``cartoons/manifest.json`` instead, and the two
#: limits that bear on this panel are recorded at :data:`ROLE_CARTOON`.
CARTOON_DIR = f"{AGENTICCRE}/analysis/manuscript-figs/assets/cartoons"
CARTOON_MANIFEST = f"{CARTOON_DIR}/manifest.json"
#: THE AUTHOR'S SECOND SOURCE, and round 28 is the first round that reads it.
#:
#: The zebrafish stage series the panel needs for the step between the reporter construct
#: and the micrographs is not in ``Fig_agent_architecture.pdf``; that file's wet-lab block
#: holds the construct, two lines of type and the four cell blobs, which is the block an
#: earlier round cut.  The series is in the author's concept cartoon, under the heading
#: "Goal: design a regulatory DNA sequence with spatio-temporal control", and it was cut
#: from there with ``assets/cropglyph.sh`` into eight standalone vector-wrapped PDFs.
#:
#: Two manifests, two source PDFs, and ONE discipline: :func:`load_cartoon` holds a glyph
#: from either file to the same three checks and asserts the source its own manifest
#: names.  The basename check is what makes a re-cut glyph fail the build, so it is kept
#: for both rather than widened to let the new files through.
CONCEPT_MANIFEST = f"{CARTOON_DIR}/manifest_concept.json"
CARTOON_SOURCES = {CARTOON_MANIFEST: "Fig_agent_architecture.pdf",
                   CONCEPT_MANIFEST: "synthetic_promoter_zebrafish_ct_tp.pdf"}
METHODS_TEX = f"{MANUSCRIPT}/sections/methods.tex"

#: WHICH OF THREE LAYOUTS THIS BUILD DRAWS, from ``AGCRE_FIG1C_VARIANT``.
#:
#: The author, 2026-10-27: "Can you adjust these points, and perhaps give me two or three
#: versions that you tried?"  Three layouts are built from this one file rather than from
#: three copies of it, so every fact, every assert and every honesty constraint below is
#: the same in all three and only the geometry differs.  Each writes its own stem, so the
#: three renders stand side by side.
#:
#: What the three spend the page on, and the measurement the author asked for -- the
#: height of panel c's lower half, which is everything under the run strip's tag row:
#:
#: ``v1`` three columns, as round 27 ran them: a square scatter, the wet-lab chain in its
#:      own narrow column, and the plate as two channels across by three constructs down,
#:      which is the author's own plate order.  The plate pays for the square scatter by
#:      losing width.
#: ``v2`` two columns: the square scatter on the left, and on the right the wet-lab chain
#:      laid out left to right over a TRANSPOSED plate, three constructs across by two
#:      channels down.  Six tiles of a 1.91:1 frame are what make the lower half tall, and
#:      turning the plate is the one move that shortens it without shrinking a tile much.
#: ``v3`` the wet-lab chain as a full-width band directly under the tag row, with the
#:      square scatter and the transposed plate side by side beneath it.  The panel then
#:      reads strictly downwards: designed, built, predicted and imaged.
#: THE AUTHOR CHOSE v1 ON 2026-10-27, so v1 is the default and it writes the stem
#: ``assemble.py`` composes from.  What they chose it for is the plate's reading order:
#: constructs read DOWN and channels read ACROSS, so each construct keeps one line with
#: its merge and its mNeonGreen side by side.  That property is the reason v1 beat the
#: shorter v2 and nothing in this file may trade it away.
#:
#: v2 and v3 stay buildable and keep their own stems.  They are the record of what was
#: tried, and the three renders differ only below the settled run strip.
VARIANT = os.environ.get("AGCRE_FIG1C_VARIANT", "v1").strip().lower()
assert VARIANT in ("v1", "v2", "v3"), (
    f"AGCRE_FIG1C_VARIANT is {VARIANT!r}; it is one of v1, v2, v3")
#: The OUTPUT follows this file, while ``AGENTICCRE`` above still names the main checkout
#: because what it reads from there is data and a git object store, not this build's own
#: product: a worktree may not hold the gitignored campaign scratch, and the blob pin is
#: resolved by content from any clone. Writing was the part that had to move, or a build
#: run from a worktree silently overwrites the main checkout's panel with its own.
OUT_STEM = (os.path.join(_MFIGS, "figures/panel_fig1c")
            + ("" if VARIANT == "v1" else f"_{VARIANT}"))

#: The job-34667012 session tree.  It is gitignored scratch, so every fact taken from it
#: is also written down below; when the tree is present the build checks one against the
#: other, and when it is gone the build says so instead of failing.
SESSION = ("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results"
           "/notochord_16hpf/piglet14a_minP_mNG_job_34667012")
SESSION_DIR = f"{SESSION}/session_20260703_105455_2e82a7ed"
ISM_DIR = f"{SESSION}/ism_csv"
ISM_INPUT = f"{ISM_DIR}/agenticcre_decima_optimize_2w88nk1g/input.json"

# --------------------------------------------------------------------------- facts
#: One role name for the whole figure, and since round 23 ONE PLACE holds it.
#:
#: This line used to be ``dict(NAME, aiml=NAME["aiml"].replace(" Research", ""))`` and
#: panel a carried the same surgery, so three panels agreed on a spelling by each editing
#: the same string the same way. ``agstyle.FIG1_LABEL`` is the dict that exists for this,
#: and its own comment already said no panel may shorten a name locally.
LABEL = FIG1_LABEL

#: Decima tracks behind T and B on the x axis, from ``ml_prediction_report.json`` meta.
#: The AI/ML row of the run strip prints them, in the axis label's own notation, and
#: :func:`verify_run_facts` checks both against the run.
N_TARGET, N_BACKGROUND = 1, 24

#: What the middle tag calls the oracle, and the string both re-scored files must carry.
#: Round 8 called it "Decima", which is the human model.  ``methods.tex`` states that two
#: zebrafish Decima checkpoints exist, that "Activities do not transfer between the two",
#: and that the checkpoint is named beside every reported activity; this panel reports
#: activities, on the x axis and on the AI/ML row of the run strip.  The repository's own
#: glossary also keeps Decima and DanioDecima as distinct terms.
ORACLE_NAME = "DanioDecima, Zebrahub"
ORACLE_PREFIX = "DanioDecima zebrahub"

#: Role -> (turns, result line or None).  Every number and every claim here is checked
#: against the session tree by :func:`verify_run_facts`.  Nothing in this table is stated
#: anywhere else in the panel.  The AI/ML row gives the two Decima track counts in the axis
#: label's own notation, so the row doubles as the axis's key; it does not repeat the round
#: count, which the plot now names on its own top row.
#: The comp biologist's own motif scan of the shipped noto-seeded molecule, from
#: ``interpretation_report.json``.  60 hits from 15 transcription factors, by a genuine
#: CisBP scan: that molecule's entry is the one whose ``method_used`` is
#: ``genuine_cisbp_pwm_scan``.  The number is drawn with the molecule's name on it, because
#: the other ISM designs were scanned by a coarse IUPAC-consensus fallback and their counts
#: are not this number.  70 hits is three *endogenous* windows (C03_foxa2, C08_sox9a,
#: C12_col11a1b), which is where the spec's "70 motif hits" came from.
MOTIF_ID, MOTIF_HITS, MOTIF_TFS = "ISM_NOTO16_C02_noto_v2", 60, 15

#: The biologist's line carries no count.  Round 10 printed "15 TSS candidates" here, and
#: 65 mm to the right the plot printed "20 endogenous windows" over the rug.  The tag row
#: reads left to right as designed, then predicted, so 15 and 20 sat on one reading line
#: and the rug read as the retrieval this session's biologist had just returned.  It is a
#: different campaign's retrieval, and the panel would have claimed the designs beat the
#: windows the agent itself proposed.  What the row states instead is the retrieval's
#: method, which nothing else in the panel states and which carries no n to join on.
#: :func:`verify_run_facts` still asserts the 15 candidates against the run.
#:
#: "seeds" and not "retrieval", at the same two tokens.  The review found that "random" is
#: the identity of two plot rows and an attribute of none of the other three, so a reader
#: meets a row called "random start 42" among three rows whose seed is never named.  The
#: three C rows were optimised from these candidates, so this is where their seed strategy
#: is stated; the word also says what the biologist's output became, which "retrieval" did
#: not.  Naming the seed on all five row labels is the fix the review asked for and the
#: panel cannot buy it: it is about nine tokens against one spare, and the row label is the
#: string the image grid repeats, so "C02, TSS seed" would have to stand under a photograph.
#: The design stage, from ``biologist_report.json``'s own ``timepoint``.  It is printed on
#: the middle tag and nowhere else: see :func:`main` for why it left the orchestrator's
#: line.
DESIGN_STAGE = "16 hpf"
#: The length of the element every row of the plot optimises, from
#: ``ml_prediction_report.json`` meta and from the scaffold string both re-scored files
#: carry.  The AI/ML row states it, and nothing else in the panel does.
ELEMENT_BP = 200
#: Rounds of greedy exhaustive ISM, from the optimiser's own ``input.json``.  It is the
#: quantity the plot's two marks are the two ends of, and the AI/ML card now states it, so
#: "what changed during optimization" is on the page rather than only in the marks.
N_ROUNDS = 100
RUN_SEED_NOTE = "the seed strategy is named once, on the biologist's card"
#: Role -> (turns, what that role handed on).  The result line is the HANDOFF now, and
#: that is round 19's change.
#:
#: The round-18 review found the strip listing roles and counts and barely explaining the
#: design process: "'TSS-proximal seeds,' '200 bp element,' and 'C02: 60 hits, 15 TFs' do
#: not reveal what was requested, what the model predicted, what changed during
#: optimization, or what the motif hits establish."  Each card now names the object that
#: left that role and reached the next one, so the four cards read as a chain:
#:
#:   a cell type was asked for  ->  windows at its genes' starts  ->  an element optimised
#:   over a hundred rounds  ->  motifs annotated on the molecule that was built.
#:
#: The biologist's card carries no count, and that is a standing fix, not an oversight.
#: Round 10 printed "15 TSS candidates" here while the plot printed "20 endogenous
#: windows", and the two numbers read as one population: the rug is a different campaign's
#: retrieval and the panel would have claimed the designs beat the windows the agent
#: itself proposed.  :func:`verify_run_facts` still asserts the 15 against the run.
#:
#: "predicted" on the comp biologist's card is the review's own wording: the motif hits are
#: a CisBP PWM scan of a designed sequence, not a measurement in an animal.
#: Whether the comp biologist's card names the round-1 block ("C02 v1 poly-T cut").  Off
#: since 2026-11-10: see the comp entry below.
COMP_V1_ON = False
RUN = [
    # "goal:" dropped. It is the first card of a left-to-right run strip, so a reader knows
    # the first thing is what was asked for; the word was the cheapest in the panel and the
    # budget needed one back for "grouped by outcome, not ranked".
    ("orchestrator", 44, "notochord, 16 hpf"),
    # "seeds" and not "seed windows", as of round 23.  The card's glyph now DRAWS the
    # window: the author's own slab stands immediately upstream of the author's own gene
    # model with the role's rule under it, so the word that named the object is said by
    # the picture and the line says what the object became.  One word, and it is the word
    # the comp biologist's card needed to carry its version.
    # ROUND 25 NAMES THE THREE SEED GENES, and it closes the one question the round-24
    # review asked of this strip that the panel could answer: "A reader cannot learn
    # which seed produced C02."  They could not: the seed gene is inside the design id,
    # ``ISM_NOTO16_C02_noto_v2``, and the plot sets that row as "C02 v2".  The biologist's
    # own report lists fifteen TSS-proximal candidates and the first three of them, in
    # order, are tbxta, noto and foxa2, which are C01, C02 and C03.  Six words put the
    # mapping on the page, and :func:`verify_run_facts` reads all three out of
    # ``biologist_report.json`` and off the design ids on every build.
    #
    # The count stays off the card, and that is a standing fix rather than an oversight:
    # round 10 printed "15 TSS candidates" here while the key over the plot printed a
    # count of twenty natural windows, and the two numbers read as one population.
    ("biologist", 61, ("TSS-proximal seeds", "C01 tbxta, C02 noto, C03 foxa2")),
    # "ISM" leads the line, and that is the cheapest answer available to the round-20
    # review's finding that "the nucleotide heatmap ... [has] no identified quantity".
    # The glyph above this line is the author's own ISM heat map, A/C/G/T down the side
    # and position across, and the word that names what made it now stands directly under
    # it at the head of the line rather than buried at the end.  What the map's COLOUR is
    # -- the change in predicted activity when that base is substituted -- costs four
    # words this panel does not have, and it is a caption fact.
    #
    # ROUND 22 PUTS THE OBJECTIVE ON THIS CARD, against the round-21 review's finding that
    # the strip's results "do not explain the selection rationale, optimization objective
    # or consequence of motif analysis".  The run's own ``input.json`` carries
    # ``objective_mode: log_gap``, and the word this card uses for that quantity is the
    # word the y axis uses for it, ``specificity``, so the card and the axis name one
    # thing once: see :func:`verify_run_facts`.  What left the card to pay for it is
    # ``200 bp element``, which moved to the wet-lab column, where it labels the part of
    # the reporter construct that IS the 200 bp element.
    # ROUND 24 NAMES WHAT THE MAP ABOVE THE LINE ENCODES.  The round-23 review: "an
    # unlabeled sequence heatmap ... A reader cannot tell what the model scores, what the
    # heatmap encodes".  The glyph is the author's own ISM map, A/C/G/T down the side,
    # position across, and the author's own key under it reading lower to higher.  What
    # that colour IS, in this run, is the objective: ``input.json`` carries
    # ``objective_mode: log_gap`` and the y axis of the plot calls that quantity
    # ``specificity``, so the card can name the map in the axis's own word.  "per base" is
    # what the four rows of the map are, and the round count moves to a second line
    # because the statement is 28 characters in a 32-character measure.
    #
    # ROUND 26 ADDS THE DELTA, AND IT IS ONE TOKEN THAT CHANGES WHAT THE MAP MEANS.  The
    # round-25 review: "'ISM: specificity per base' does not establish whether color
    # represents an absolute mutant score or a change."  It is a change.  In silico
    # mutagenesis scores the molecule once per substitution and the cell carries that
    # substitution's EFFECT on the objective, which is why the author's own key reads
    # lower to higher about a midpoint rather than from a floor.  A word would have cost
    # a word; the symbol costs a token and no reader of a sequence figure has to learn
    # it.
    ("aiml", 162, ("ISM: Δ specificity per base,", f"{N_ROUNDS} rounds")),
    # The consequence of this role's work, which is what the review asked for: the scan is
    # an annotation of the molecule that shipped, and the BLOCK is the decision.  The comp
    # biologist's round-1 report raised one blocking issue, a poly-T homopolymer that made
    # ``ISM_NOTO16_C02_noto`` unsynthesizable, and what shipped and reached an embryo is
    # the revision, ``..._v2``.  :func:`verify_run_facts` reads both out of the session
    # tree and checks that v1 and v2 are the two names of one molecule's two versions, so
    # the three tokens cannot drift from the run.
    #
    # ROUND 23 REWRITES THIS CARD AGAINST THE ROUND-22 REVIEW'S FIRST BLOCKER: the card
    # "ends with 'C02: 60 CisBP hits, v1 blocked,' while the middle column lists C02 as
    # shipped and the microscopy shows C02, without explaining how the block was
    # resolved.  State what was blocked and identify the version that was shipped and
    # imaged."  That is right, and it was two defects at once.  The card named a decision
    # without naming its cause, and it named a version the rest of the panel did not use:
    # every other place said "C02", so a reader met a blocked C02 on the card and a
    # shipped C02 three columns later with nothing between them.
    #
    # Both are closed here.  The card says what the block was -- a poly-T homopolymer
    # that made the molecule unsynthesizable, which :func:`verify_run_facts` reads out of
    # the comp biologist's own round-1 report -- and says that v2 shipped.  And the row
    # label of this molecule is now "C02 v2" in all three places that set it, so the
    # thing the plot marks, the thing the shipped list names and the thing the photograph
    # is of all carry the version the card hands over.  See :data:`DESIGN`.
    #
    # What left the card to pay for it is the hit count.  The same review: "Move '60 CisBP
    # hits' to the caption unless its relevance is explained."  60 hits from 15 TFs is an
    # annotation of a molecule and no decision in the run turned on it;
    # :func:`verify_run_facts` still checks both numbers against the run on every build and
    # prints them, so the caption's figures stay bound to the session tree.
    # It wraps, and the wrap is what a 38 mm card costs.  Set as one line the statement
    # measures 37.7 mm of type in a 34.4 mm measure, and the three ways of shortening it
    # each drop something the review asked for: the molecule's name, the word "blocked",
    # or the version that shipped.  A third line on one card costs the strip 2.7 mm of
    # height and keeps all three.  :data:`STRIP_H` carries it for every card, so the four
    # still share one baseline grid.
    #
    # ROUND 25 NAMES THE GLYPH ABOVE THE LINE.  The round-24 review: "the five colored
    # rectangles at far right have no identities or explained relationships ... Identify
    # meaningful sequence features in the final strip or remove its unexplained colored
    # blocks."  The strip is the author's own ``motif_scan_track`` and the blocks are
    # transcription-factor motif hits from a CisBP scan, which is this role's own method
    # and the thing its line is already about; it was simply never said.  Three words,
    # and they turn a decorative band into the output of the step it stands over.
    #
    # The hit count is still not drawn.  60 hits from 15 TFs is an annotation and no
    # decision in the run turned on it, the glyph shows five blocks and not sixty, and
    # :func:`verify_run_facts` checks both numbers against the session tree on every
    # build so the caption's figures stay bound to the run.
    #
    # ROUND 26 MAKES THE LINE SAY WHAT CHANGED AND WHAT WAS FOUND.  The round-25 review:
    # "the motif colors have no identities ... Make the Comp Biologist result show the
    # rejected poly-T feature and accepted revision, so readers can understand what
    # changed between C02 versions."  Both halves are in the run and neither was on the
    # card.  WHAT CHANGED: round 1's blocking issue was a 13 bp poly-T homopolymer in
    # ``ISM_NOTO16_C02_noto``, and ``revise_note`` records the edit that cleared it --
    # ``TTTTTTTTTTTTT -> TAGATTAGATCAG``, longest homopolymer 5 against a synthesis
    # threshold of 6 -- so "poly-T cut" is the event and not a paraphrase of it.  WHAT
    # WAS FOUND: of the 15 TFs the CisBP scan hit at p < 1e-4, two sit in the curated
    # driver families this run scans for, ``foxo4`` in Forkhead and ``sox19b`` in
    # HMG-box_SOX.  Those two names are the identities the review asked for, and they are
    # read out of ``interpretation_report.json`` and asserted against the card by
    # :func:`verify_run_facts` rather than typed from memory.
    #
    # "v2 shipped" left the card and the built column says it: ``3 shipped`` stands over
    # a list whose first name is "C02 v2".  Saying it twice cost a word the control row
    # needed for "not C01".
    #
    # The two names do NOT key the glyph's five coloured blocks.  The blocks are the
    # author's schematic of a scan and there are 15 TFs behind 60 hits, so a colour-to-
    # name mapping would be an invention.  What the line claims is what the scan returned.
    # 2026-11-10, the author: "C02 v1 poly-T cut is too esoteric and technical so we shld
    # omit".  The block is still verified against the run (:func:`verify_run_facts`), for
    # the caption; the card says what the comp biologist found in the molecule that
    # shipped, and with no v1 on the page the "v2" goes with it.
    ("comp", 62, ("C02 v1 poly-T cut", "v2 CisBP drivers foxo4, sox19b") if COMP_V1_ON
     else "CisBP drivers foxo4, sox19b"),
]
ROLE_JSON_KEY = {"orchestrator": "orchestrator", "biologist": "biologist",
                 "aiml": "ai-ml-scientist", "comp": "comp-biologist"}


def run_line(key):
    """One role's result line as one string, whether it is set on one line or two."""
    r = dict((k, v) for k, _, v in RUN)[key]
    return r if isinstance(r, str) else " ".join(r)


def seed_pairs():
    """The (row label, seed gene) pairs the biologist's card prints, parsed off the card.

    The card is the one place the pairs are written, so they are read back out of it
    rather than declared twice: :func:`verify_run_facts` then checks every pair against
    the biologist's own candidate list and against the design id that row belongs to.
    """
    import re
    return re.findall(r"\b(C\d\d)\s+([A-Za-z][A-Za-z0-9]*)", run_line("biologist"))
#: The round-1 blocking issue the comp biologist raised, and the molecule it produced.
BLOCKED_ID, BLOCKED_TYPE, REVISED_ID = ("ISM_NOTO16_C02_noto", "unsynthesizable_sequence",
                                        "ISM_NOTO16_C02_noto_v2")

#: Design id -> (row label, per-molecule ISM trajectory file, recorded round 1 T and B).
#: The recorded pair is the fallback when the scratch tree is gone, and the check against
#: the tree when it is there.
#:
#: The C01 row is called "C01" and the verdict is on its mark: see :func:`draw_plot`.
#: Rounds 4 to 13 called it "C01 audit fail" and then "C01 off-target", and the second name
#: broke in two ways at once.  Its disc sits at 1.200 on an axis labelled log-gap, and
#: 1.200 is C01's own target-against-background separation, not an off-target magnitude --
#: the off-target number is ``worst_offtarget`` and no mark in the panel carries it -- so
#: the row read "C01 off-target = 1.20".  And the name put the verdict on one of the two
#: grey rows while the other grey row, random start 1337, passes the rule and was simply
#: ranked fourth; one ink said "not shipped" and "failed an audit" at once.
#:
#: "random start 42" and not "random 42": both rows are agent designs, and what was random
#: is where the optimisation started.  The top row's disc sits furthest right in the plot,
#: so round 6 printed "random 42" on the winning row and the panel's loudest one-look
#: statement became "a random sequence beat the agent's designs".
DESIGN = {
    "ISM_random_seed_42":     ("random start 42",   "random_seed_42_ism.csv",     0.440184, 0.291383),
    # "C02 v2" and not "C02", as of round 23.  The comp biologist's card hands over a
    # version -- v1 was blocked by a poly-T homopolymer and v2 shipped -- and the three
    # places this string is set are the plot's row name, the shipped list and the line
    # over the photograph.  All three now carry the version, so the molecule the card
    # hands on is the molecule the panel goes on to photograph.
    "ISM_NOTO16_C02_noto_v2": ("C02 v2",            "NOTO16_C02_noto_v2_ism.csv", 0.204493, 0.119036),
    "ISM_NOTO16_C03_foxa2":   ("C03",               "NOTO16_C03_foxa2_ism.csv",   0.115186, 0.056667),
    "ISM_NOTO16_C01_tbxta":   ("C01",               "NOTO16_C01_tbxta_ism.csv",   0.427411, 0.208393),
    "ISM_random_seed_1337":   ("random start 1337", "random_seed_1337_ism.csv",   0.171011, 0.106860),
}
#: seed 777 is byte-identical to seed 42 (the generator's seed is hardcoded), so it is one
#: molecule with two CSV rows and it gets no row of its own.  The caption says so.
DUPLICATE_OF = {"ISM_random_seed_777": "ISM_random_seed_42"}

#: The two constructs that reached embryos, in the order the plot lists them, which is
#: alphabetical and not by score: see :func:`load_designs`.  Each is
#: (design id, merge image, mNeonGreen image), naming two files of :data:`MICRO_DIR`.  The
#: unit's name is not stated here: it is ``DESIGN[id][0]``, the same string the plot sets
#: as that molecule's row label, so the two cannot drift apart.
#:
#: Both images of a pair are drawn exactly as the author's figure carries them.  The merge
#: is the author's own brightfield with the author's own mNeonGreen laid over it, and that
#: overlay is the row's subject rather than something to subtract: it is where a reader
#: reads the expression against the anatomy.  Rounds 4 to 16 took ``min(R, G, B)`` of this
#: frame to drop the overlay, re-mapped the remainder onto a chosen output pair, and drew
#: the lower row as an inverted per-tile percentile stretch under a display gamma.  Every
#: one of those is an adjustment the author's own rule refuses on real experimental data,
#: and :func:`_assert_as_acquired` is the check that keeps them out.
#:
#: The construct, the channel and the grid cell of each file are read from the manifest and
#: checked against this table, so a renamed or re-pointed file fails the build;
#: :func:`_assert_frames_pair` then re-derives the merge/mNeonGreen pairing from the pixels
#: alone, across all three rows of the author's grid including the control.
IMAGED = [
    ("ISM_NOTO16_C02_noto_v2", "r2c1_design1_C02_brightfield.png",
     "r2c2_design1_C02_mNeonGreen.png"),
    ("ISM_random_seed_42", "r3c1_design2_randomseed42_brightfield.png",
     "r3c2_design2_randomseed42_mNeonGreen.png"),
]
#: The control pair, and it is drawn.
#:
#: Rounds 4 to 17 loaded it and showed two of the three validation results.  The argument
#: was ``methods.tex``: "We draw no comparison between the control and design arms, which
#: differ in element species, element length and promoter architecture".  Dropping the
#: third result is not what that sentence asks for.  It asks for the comparison not to be
#: drawn, and a panel that shows three units and says on the page what separates the first
#: one from the other two does exactly that, where a panel that shows two units and leaves
#: the third in a supplement has edited the experiment instead of qualifying it.
#:
#: What the control is, and what it is not.  ``methods.tex`` orders seven plasmids: "Five
#: carry a 329 bp insert, a 200 bp designed element followed by the 129 bp mouse
#: beta-globin minimal promoter, and two carry a *tbxta* control element".  The control arm
#: is therefore a *tbxta* element and not one of the five designs.  The micrograph
#: manifest's own ``construct`` field reads ``ISM_NOTO16_C01_tbxta`` for this row and flags
#: itself: ``construct_name_is_inferred`` is true, and the basis it gives is that the row
#: label matched one of four names in the author's figure.  That inference conflates the
#: control element with the ISM design seeded from a tbxta window, which is the C01 row of
#: the plot.  The panel prints the manifest's ``role`` and the gene its own
#: ``label_in_original`` carries -- "tbxta control" -- and binds this unit to no row of the
#: plot.  :func:`load_micro` asserts the role, the gene and the inference flag.
CONTROL = ("control", "r1c1_control_tbxta_brightfield.png",
           "r1c2_control_tbxta_mNeonGreen.png")
#: What the grid's first row is called, in one place.  It is the manifest's own
#: ``label_in_original`` and it binds to no row of the plot, which :func:`main` asserts.
CONTROL_ROW_NAME = "tbxta control"
#: The grid, top to bottom, in the author's own row order: control, then the two designs.
#: :func:`load_micro` asserts this against the manifest's ``row`` field, so the order on
#: the page is the order of the author's own plate and not a choice made here.
GRID_ROWS = [CONTROL] + IMAGED
#: What the control's name line says after the gene, and the one thing the panel may not
#: leave to the caption: these three units are not one comparison.  It is the short form of
#: the Methods sentence :func:`verify_imaging_facts` reads on every build.
#: Round 23 put it in brackets.  Both strings print in the body's ink now, and set side
#: by side at one weight they read as one phrase: "tbxta control different element and
#: promoter".  The brackets are punctuation and cost the panel no word.
#:
#: ROUND 25 ADDS "unscored:", AND IT IS NOT THE WORD THE ROUND-24 REVIEW ASKED FOR.  That
#: review: "nowhere states that this control fails the 50% off-target rule ... Add 'fails
#: predicted off-target rule' to the control identification."  The finding is right and
#: the fix would be a false statement.  The control arm is a *tbxta* control ELEMENT on
#: its own promoter, and ``methods.tex`` says so: five of the seven plasmids carry a
#: designed element and two carry that control.  It is not one of the six rows of
#: ``notochord_ranked.csv`` and it is not one of the twenty re-scored windows, so no
#: oracle ever scored it and the panel holds no prediction to call passed or failed.
#: ``ISM_NOTO16_C01_tbxta`` is a different molecule that does fail the rule, and binding
#: the control to C01's verdict is the exact conflation the micrograph manifest already
#: makes and the panel already refuses: see :data:`CONTROL`.
#:
#: What the review actually found is that the control's relationship to the screening was
#: missing, and one word supplies it: the row has no disc in the plot because nothing
#: predicted it.  :func:`load_micro` asserts the claim against both scored tables.
#:
#: ROUND 26 NAMES THE ROW IT IS NOT.  The round-25 review: "the microscopy correctly
#: marks tbxta as a control, but its relationship to the plotted C01 tbxta seed remains
#: easy to confuse ... clarify that it is a different construct from C01."  Two rows of
#: this panel carry the gene *tbxta*: the control arm, which is a *tbxta* element on its
#: own promoter and which no oracle scored, and ``ISM_NOTO16_C01_tbxta``, a designed
#: element optimised from a *tbxta* seed window, which is the open disc in the plot.
#: Conflating them is the exact error the micrograph manifest makes -- see
#: :data:`CONTROL` -- so the panel now refuses it in words as well as by structure.  The
#: word "and" pays for "not C01" and the comma does its work.
CONTROL_NOTE = "(unscored, not C01: different element, promoter)"
#: The display caveat, and it stands ABOVE the grid rather than under it.
#:
#: The round-17 review measured the defect: the tiles invite a comparison of fluorescence
#: strength and the sentence that refuses it was a footer, read after the comparison has
#: been made.  It is now the first line of the block, between the tag that names the block
#: and the first photograph, so a reader meets the qualifier before the pictures.
#:
#: It says what to read off the pictures as well as what not to.  "as acquired" is the
#: claim :func:`_assert_as_acquired` tests; "not exposure-matched" is why the second half
#: follows; "compare pattern, not brightness" is the instruction, and pattern is what the
#: three units genuinely differ in.
#: ROUND 23 CUTS "not brightness".  The round-22 review: "the microscopy preamble
#: contains several sentences before the reader reaches an image ... Compress the
#: microscopy notice."  Its own suggested wording drops "as acquired", which is the one
#: claim here that :func:`_assert_as_acquired` proves on every build, so what goes instead
#: is the half of the instruction the other half already carries: a reader told to compare
#: pattern has been told what to compare, and the clause before the colon says why
#: brightness is not it.  Two tokens, and they buy the version on the three row labels.
#: ROUND 28 TRIED TO PUT "one magnification" BACK AND MEASURED WHY IT CANNOT GO HERE.
#: Two reviews asked the same question from the plate -- "only the left, tbxta-control
#: merge tile carries a 500 um scale bar.  The C02 and random-start tiles have no visible
#: spatial calibration" -- and the answer is that the six frames stand at one
#: magnification, which the author's own plate states by drawing one bar for all of them
#: and which :func:`draw_micro` proves on every build: one printed width, and six aspects
#: agreeing to 0.13 per cent.  Said on this line the sentence measures 75 mm against a 68
#: mm block in the narrowest layout and the build refused it.  It stays a caption fact,
#: as round 26 left it, and the refusal is recorded here rather than rediscovered.
MICRO_CAVEAT = "as acquired, not exposure-matched: compare pattern"
#: The yolk, and the one thing the panel may not leave to a caption.
#:
#: The round-18 review's blocker: "neither the yolk nor its autofluorescence is identified;
#: the mNeonGreen heading encourages readers to attribute visible fluorescence to the
#: reporter."  The yolk is the largest object in every frame and its interior carries more
#: green than the frame's mean, so a reader who takes that for reporter signal reads an
#: expression pattern that is not there.  WHY it carries that green is not measured here
#: and the panel no longer says: see :data:`MICRO_YOLK`.
#:
#: Round 18 refused to mark it and said why, and the refusal was about a bad anchor rather
#: than about marking: it had tried the brightest block of the GREEN channel once the
#: sparse bright signal was dropped, which lands on the dorsal expression line of the
#: control because the control's signal is six times brighter than random start 42's.  An
#: anchor read off the fluorescence is read off the claim under test.
#:
#: :func:`yolk_anchor` reads the BRIGHTFIELD instead and asks a question with one answer:
#: where is the largest circle that fits inside the specimen.  At 2 dpf, lying laterally,
#: that is the yolk, and nothing else in the frame is close.  All three anchors were
#: rendered and looked at before this line was written.
#:
#: "rings" and not "marks", because round 21 changed the mark: it is the measured extent
#: of the yolk now and not a dot at its centre.  The review's finding was about the
#: crescents of green that lie along the yolk's margin, which a dot leaves unexplained;
#: a ring at the measured radius puts the boundary on the page and the reader can see
#: which green is on the yolk.  See :data:`YOLK_RING_FRAC` and :func:`measure_yolks`.
#: ROUND 22 PUTS THE WORD ON ALL THREE TILES and makes the line darker and shorter.  The
#: round-21 review: "the yolk warning appears above the microscopy in pale gray, while
#: only the control row's dashed circle contains the word 'yolk'.  The circles in the two
#: design rows can still be read as highlighted reporter-positive regions."  That is a
#: real reading and the fix is the obvious one: each of the three mNeonGreen tiles now
#: carries the word inside its own ring, which is where :func:`measure_yolks` proves the
#: interior is dark and clean of bright signal, and the line above the grid is set in the
#: ink the rest of the block's text takes rather than in the muted grey.
#:
#: What the line says changed with it.  It said where the mark was and what the yolk does;
#: the three labelled rings say the first, so the line says the second and the inference
#: it blocks.  The band is not named any more: the reader is on the mNeonGreen column,
#: whose own heading names it, and "not reporter signal" is the whole point of the
#: sentence.
#: ROUND 28 TAKES THE WORD "autofluorescence" OFF THE PANEL, on a correction to the brief
#: dated 2026-10-27 and verified against the bench record.  The word names a MECHANISM and
#: no reporter-free specimen was ever imaged, so nothing in this work distinguishes
#: autofluorescence from any other source of diffuse green; the bench record
#: (``c03-negative-result.md``) calls it "most likely" autofluorescence and leaves it
#: open.  What IS measured, by :func:`measure_yolks` on every build, is that the yolk's
#: interior carries more green than the frame's mean and holds no reporter puncta.  Those
#: two are what the line now says, and the second half is the inference a reader has to be
#: stopped from making.
#: NOTHING IS PRINTED ABOUT THE YOLK ANY MORE, and the author chose that over rewording
#: it.  Round 28 first replaced "autofluorescence" with "diffuse signal", because the word
#: names a mechanism nothing in this work measures; the author then ruled the whole label
#: off the panel and gave the explanation to the caption.
#:
#: WHAT STAYS.  The dashed anchor circle stays on every mNeonGreen tile, and every
#: measurement behind it stays in the build: :func:`measure_yolks` still proves on each
#: frame that the circle's interior holds no reporter puncta and still carries more green
#: than the frame's mean, and still refuses the "brightest object" claim.  The panel stops
#: printing a word about it; the build does not stop checking it.
MICRO_YOLK = None
#: What the two column headings say.  "same field" is the round-18 review's minor finding
#: about calibration: the two tiles of a row are one acquisition of one specimen, so the
#: bar drawn on the merge is a length for the mNeonGreen tile beside it.  That all three
#: ROWS share it as well is stated beside the tag that names the block: see :func:`main`.
MICRO_HEADS = ("merge", "mNeonGreen, same field")
#: What the two channel labels say when the plate is turned, which is :data:`CHAN_CLEAR`'s
#: layout.  "same field" leaves, and it is not a cut: the two frames of one construct are
#: then stacked in one column under one name, which says they are one acquisition of one
#: specimen more plainly than the words did.  The two words it gives back are what pays
#: for :data:`BUILT_KEY` in the two layouts that use it.
MICRO_HEADS_COLS = ("merge", "mNeonGreen")
#: No crop.  Rounds 7 to 16 drew one measured box over all four tiles#: No crop.  Rounds 7 to 16 drew one measured box over all four tiles, tightened against
#: where the fluorescence was.  Cropping is on the manifest's own list of what was not done
#: to these images, and a box set from where the signal is, is a selection made on the
#: quantity under test: that box took 20 per cent of the area off and raised the ink of a
#: signal tile by about a quarter, which is gain by another name.  Each image is drawn
#: whole, at its own pixels, and :func:`_assert_as_acquired` proves it.
#:
#: Round lengths the bar may take, longest first.  :func:`scalebar` draws the first one
#: that prints inside :data:`SCALEBAR_SPAN` of the tile.
PANEL_LETTER = "c"
SCALEBAR_CHOICES = (500, 250, 200, 100)
#: The window a bar may print in, as a fraction of the drawn tile.  The ceiling came up
#: from 0.30 in round 16 so that the 500 um bar, at 0.304, is reachable.  The 250 um bar
#: it replaces printed 3.81 mm under a label of 5.51 mm, so the number overhung the length
#: it named by 0.85 mm on each side and the bar read as shorter than its own caption; at
#: 500 um the bar is 7.62 mm and the label sits inside it.  A third of a 25 mm tile is
#: still a bar and not a rule.
SCALEBAR_SPAN = (0.12, 0.32)
#: Nothing here maps a pixel, because nothing on this row is mapped any more.
#:
#: What stood here through round 16 was a display pipeline, and its whole history is worth
#: one paragraph so it is not rebuilt.  The lower row was inverted to grey, scaled between
#: each tile's own 98th and 99.5th percentile of green, and raised to a display gamma of
#: 0.30; the upper row dropped the author's fluorescence overlay with ``min(R, G, B)`` and
#: re-mapped the remainder between a chosen dark point and a chosen field level.  Each step
#: was argued for and each was measured, and together they put two embryos on one page that
#: a reader could not compare: a per-tile stretch divides every tile by its own brightest
#: pixels, so the one quantity a reader takes off two pictures side by side -- how much
#: each one glows -- was set to the same value by construction.  The manifest records the
#: size of what that erased: the raw 99.5th percentile of green runs 0.871 for the control,
#: 0.310 for C02 and 0.137 for random start 42, a real three- to six-fold spread.
#:
#: The author's rule is that real experimental data goes on the page as it was acquired.
#: The four images are therefore drawn with ``imshow`` at their own pixels and their own
#: values, and :func:`_assert_as_acquired` checks on every build that what reaches the axes
#: is element-for-element the file on disk, whose digest is in turn checked against the
#: manifest.  There is no floor, no ceiling, no gamma and no channel arithmetic to record.
#:
#: Two findings the processing had been carrying are not lost, they moved: the yolk's
#: interior carries diffuse green in both frames, and no specificity comparison
#: is available (``08_specificity.py`` returned REFUSED on all 23 imaged series, gamma was
#: active on both rigs and no reporter-free specimen was imaged).  Both are caption facts
#: now.  The yolk was marked with an arrowhead on each signal tile through round 16,
#: because the p98 floor and the 0.30 gamma had lifted a dim broad plateau into the same
#: ink as the bright sparse expression.  As acquired the two populations separate on their
#: own: the expression is the brightest thing in either frame and the yolk is a faint haze
#: under it.  The arrow pointed at a collision the display was making, so it goes with the
#: display that made it.

#: Every drawn string is registered here, and :func:`audit_text` proves from the rendered
#: SVG that the list is complete.
WORDS: list[str] = []
#: Strings the panel draws that are not content: the panel's own address.  They are
#: counted and printed separately rather than quietly dropped.
CHROME = ("c",)
#: What the panel may print, counted from the rendered SVG.
#:
#: Both counts are taken from the SVG's own text elements, after the figure is written, so
#: no string can be outside them: a tick label the axis drew, a string a helper forgot to
#: register, and a number are all in the file on the same footing.  The ceiling is the
#: panel's own total at the last review, so every new string has to displace an old one or
#: the budget has to be re-argued in writing, which is what this block is.
#:
#: Round 18 stood at 97 tokens and 73 words against a 108 / 86 ceiling.  Round 19 stands at
#: 143 and 113, and the panel grew by 20 mm of height to carry them.  Four findings of the
#: round-18 review are what the 46 tokens bought, and nothing else was added:
#:
#: * **The run strip's handoffs, +23.**  The review: the strip "lists roles and counts but
#:   barely explains the design process ... do not reveal what was requested, what the
#:   model predicted, what changed during optimization, or what the motif hits establish."
#:   Four cards now carry the object each role handed on and its own role name and turn
#:   count, where round 18 carried four counts, four names, four fragments and a total.
#: * **The mark key, +22.**  The review found "round 1" and "round 100" floating over x
#:   positions and the open/filled rule in "a small sentence below the marks", and asked
#:   for "a compact key identifying tick = round 1 and circle = round 100" with open
#:   circles "explicitly labelled as failing the off-target rule".  Three lines now carry
#:   the three marks, the two pass counts the review asked to see compared, and the
#:   arithmetic of six ranked rows against five molecules.
#: * **The yolk, +11.**  The blocker: "neither the yolk nor its autofluorescence is
#:   identified".  One line and one drawn ring; the ring is repeated on each mNeonGreen
#:   tile and the word "yolk" stands beside one of them.
#: * **Calibration and the shared field, +8.**  "The other specimens appear at different
#:   apparent sizes, and their spatial calibration cannot be established from the panel."
#:
#: Against that the panel gave back the reporter-construct glyph it could not label
#: honestly, the turn total and its unit, the word "open" in front of the rule the drawn
#: ring now states, and the rug's second count, which moved to the key beside the count it
#: is compared with.
#:
#: A ceiling that forces a figure to leave out the warning its reviewer called a blocker
#: has stopped doing the job it was set for.  What it is still for is to make every new
#: string pay for itself, and the list above is the receipt.
#:
#: ROUND 22 STANDS AT 118 WORDS AGAINST ROUND 21'S 109, and the panel gave back eight
#: tokens before it asked for any.  What it gave back:
#:
#: * **The yolk line, -4.**  "rings the yolk, which autofluoresces in the mNeonGreen band"
#:   became "yolk: autofluorescence, not reporter signal".  Where the mark is is now said
#:   by the mark: the word stands inside all three rings rather than inside one.
#: * **The cloud's in-plot label, 0.**  ``natural windows`` moved into the key, where it
#:   stands beside its own front and over the open disc it was being confused with.
#: * **"reporter construct", -2.**  The three parts of the construct are named under it
#:   now, which says what the object is without naming the object.
#: * **"target cell type", -2.**  The ring is on one of four cells and the word under it
#:   is ``target``; "cell type" was the cartoon describing itself.
#: * **The element length, 0.**  It left the AI/ML card for the construct's parts list,
#:   and the objective took its place on the card.
#:
#: What the seven bought, each against a named finding of the round-21 review:
#:
#: * **The construct's three parts, +5.**  "Label the regulatory element, promoter and
#:   reporter sufficiently to explain what was built."
#: * **The two fronts, +2.**  "The staircase through natural windows and the arc around
#:   random start 42 share the legend label 'Pareto front' ... the staircase cannot
#:   represent the combined frontier."
#: * **"inject into embryos", +3.**  "Connect the reporter construct through an explicit
#:   embryo-testing step to the microscopy."
#: * **"yolk" on two more tiles, +2.**  "The circles in the two design rows can still be
#:   read as highlighted reporter-positive regions."
#: * **"v1 blocked", +1.**  "Make each short result explain a decision ... whether motif
#:   analysis affected selection or merely annotated C02."
#: * **"not ranked", +2.**  Not a finding of the review: a standing commitment of this
#:   panel, kept in the one place it still prints rows in an order.  See
#:   :data:`WET_SHIPPED`.
#:
#: ROUND 27 FOUND THE INSTRUMENT WRONG AND SET IT RIGHT, WHICH IS WHY THESE TWO NUMBERS
#: JUMP BY FIFTEEN WORDS WITHOUT A WORD BEING ADDED TO THE PAGE.
#:
#: Eight strings stand inside the plot's axes and every one is drawn under a white
#: stroke, because five hairlines cross the plot.  A path effect makes matplotlib write
#: that text as outlines, so the ``<text>`` elements :func:`audit_text` reads never held
#: one of them: the two notes on the natural cloud, the statement on the top disc and all
#: five molecule names were on the page and outside the count.  Rounds 19 to 26 measured
#: 117 words and printed "nothing on the page is outside the count", and both halves of
#: that sentence were wrong.  :data:`HALOED` carries the fix, and the check now runs in
#: both directions instead of one.
#:
#: THE CORRECTED COUNT AGREES WITH THE REVIEWER'S.  The round-26 review counted
#: "approximately 160 words and numeric text tokens, excluding axis ticks" while this
#: file printed 146 tokens including them.  At 164 the two records reconcile, which is
#: the cheapest evidence available that the new number is the real one.
#:
#: Nothing was cut to meet the old ceiling and nothing should be.  The fifteen words it
#: was hiding are five molecule names, "natural windows", "their Pareto front" and "beats
#: all 24", every one of them a direct label that an earlier review asked this panel to
#: put on the ink in place of a key entry.  The ceiling is the measured total, as it has
#: always been, so the displacement rule starts again from a true baseline: the next
#: string on this panel has to push one off.
#:
#: What the PAGE changed this round is a swap: the staircase through the natural windows
#: is named "their Pareto front" where it was "their front", and the disc that nothing
#: beats is named "beats the other 24" where it was "Pareto front, 1/25".  The review
#: that asked for it: "the only drawn frontier belongs to the natural windows ...
#: describe dominance rather than suggesting a trade-off that is not present".
#:
#: That swap costs two words against the corrected baseline of 131, and each one is
#: named.  "Pareto" goes onto the staircase, which is the front this plot actually
#: draws.  "the other" goes onto the disc, because the panel prints the number 24 twice
#: -- here and in "B: 24 background cell types" -- and a bare "all 24" leaves a reader
#: to choose between the marks in the plot and a set of cell types.  Nothing else on the
#: page moved, and the next string still has to push one off.
#: ROUND 28 ADDS ONE WORD, AND IT IS NAMED.  The author asked the plot to answer "which
#: of these did you build?" on its own, which needs a mark in the data and a word in the
#: key: see :data:`BUILT_KEY`.  "built" is the one word, and it is the word already over
#: the column that draws what was built, so the panel's vocabulary did not grow with it.
#: Nothing else was added and nothing was cut to pay for it, because the two layouts that
#: turn the plate give two words back on their own -- :data:`MICRO_HEADS` loses "same
#: field" when the two channels of a construct are stacked in one column -- so ``v2`` and
#: ``v3`` print 132 words against ``v1``'s 134.  The displacement rule stands: the next
#: string on this panel has to push one off.
#: ROUND 28 RAISES IT AGAIN, BY FOUR WORDS, AND EVERY ONE IS A CORRECTION RATHER THAN AN
#: ADDITION.  A correction to the brief dated 2026-10-27, checked against the run data and
#: the bench record, found three statements on this panel that were not true:
#:
#: * "round 100" named the discs, which carry each run's BEST-SCORING iterate and not its
#:   hundredth.  "best of 100 rounds" costs two words: see :data:`ROUND100_NAME`.
#: * "round 1" named the crosses, which are the state AFTER the first accepted
#:   substitution.  "after" costs one word: see :data:`TRACE_NAME`.
#: * "yolk: autofluorescence, not reporter signal" named a mechanism nothing in this work
#:   measures.  "yolk: diffuse signal, not reporter expression" costs one word and says
#:   only what :func:`measure_yolks` proves: see :data:`MICRO_YOLK`.
#:
#: A fourth correction costs nothing: "not imaged" became "not shown" on C03, which was
#: imaged.  See :data:`WET_NOT_IMAGED` for the bench record that says so.
#:
#: Nothing was cut to pay for the four, because a budget is not a reason to keep a false
#: statement on a page.  The displacement rule stands for the next string that is not a
#: correction.
#: ROUND 28's LAST PASS TAKES ELEVEN WORDS OFF, on three author rulings, and the budget
#: comes down to the measured total so the displacement rule keeps working:
#:
#: * the four turn counts, 8 tokens and 4 words: see :func:`verify_turn_counts`;
#: * the yolk label, 6 words over the grid and 1 inside the first ring: see
#:   :data:`MICRO_YOLK`;
#: * "C03 not shown, negative" became "C03 imaged, not shown", which is level.
#:
#: Nothing was added.  The next string on this panel has to push one off.
WORD_BUDGET, TOKEN_CEILING = 125, 152


def say(s: str) -> str:
    """Register a drawn string against the panel's word budget and return it."""
    WORDS.append(s)
    return s


#: THE STRINGS THE SVG CANNOT SEE, AND ROUND 27 FOUND THEM BY READING THE FILE.
#:
#: Eight strings stand inside the plot's axes -- the two notes on the natural cloud, the
#: dominance statement on the top disc, and the five molecule names -- and every one of
#: them is drawn with :data:`HALO_FX`, a white stroke under the glyphs, because five
#: hairlines cross the plot and a name needs paper under it.  A path effect makes
#: matplotlib render that text as OUTLINES rather than as an SVG ``<text>`` element, so
#: :func:`audit_text`, which reads ``<text>`` elements, never counted one of them.  The
#: build has been printing "nothing on the page is outside the count" while fifteen words
#: of the page were outside it.
#:
#: It was a check that could not fail in the direction that mattered: the stray test asks
#: whether the file holds a string no ``say()`` registered, and a string that vanishes
#: into a path answers no.  So the halo'd strings are registered here as well, and
#: :func:`audit_text` now reconciles the two records in both directions: a registered
#: string missing from the SVG has to be one of these, and these are added back to the
#: count.  A string that is registered, is not in the SVG and is not halo'd now fails.
HALOED: list[str] = []


def halo(s: str) -> str:
    """Register a string the plot draws over its own ink, under a white stroke."""
    HALOED.append(s)
    return say(s)


def audit_text(svg_path):
    """Count every reader-visible token from the written SVG, and prove nothing escaped.

    ``svg.fonttype = "none"`` keeps live text in the SVG, so the file is the one record of
    what the page actually says: a tick label the axis drew, a string a helper forgot to
    register, and a number are all in it on the same footing.
    """
    import xml.etree.ElementTree as ET
    from collections import Counter
    ns = "{http://www.w3.org/2000/svg}"
    drawn = []
    for el in ET.parse(str(svg_path)).getroot().iter(f"{ns}text"):
        s = "".join(el.itertext()).strip()
        if s:
            drawn.append(s)
    known = set(WORDS) | set(CHROME)
    stray = sorted({s for s in drawn if s not in known})
    assert not stray, f"strings on the page that no say() call registered: {stray}"
    # THE OTHER DIRECTION, WHICH IS THE ONE THAT WAS NOT BEING CHECKED.  A string drawn
    # under a white stroke is written to the SVG as outlines and not as a <text>, so the
    # loop above cannot see it.  Every registered string the file does not hold has to be
    # one of those -- see :data:`HALOED` -- and each one is added back to the count,
    # because it is on the page and a reader reads it.
    missing = list((Counter(WORDS) - Counter(drawn)).elements())
    unexplained = list((Counter(missing) - Counter(HALOED)).elements())
    assert not unexplained, (
        "a string was registered and is not in the rendered SVG, and no path effect "
        f"explains it: {sorted(unexplained)}")
    drawn = drawn + missing
    toks = [t for s in drawn for t in s.split()]
    chrome = [t for s in drawn if s in CHROME for t in s.split()]
    words = [t for t in toks if any(c.isalpha() for c in t)]
    assert len(words) <= WORD_BUDGET, f"word budget: {len(words)} words\n{sorted(words)}"
    assert len(toks) <= TOKEN_CEILING, (
        f"token ceiling: {len(toks)} reader-visible tokens\n{sorted(toks)}")
    return dict(elements=len(drawn), tokens=len(toks), words=len(words),
                chrome=len(chrome), numbers=len(toks) - len(words),
                outlined=sorted(missing))


# ----------------------------------------------------------------------- the data
def load_designs():
    """Read the designs, recompute the log-gap at the canonical epsilon, return records."""
    rows = list(csv.DictReader(open(CSV_DESIGNS)))
    assert len(rows) == 6, f"expected 6 designs, got {len(rows)}"
    for r in rows:
        r["T"] = float(r["target_mean"])
        r["B"] = float(r["background_mean"])
        r["G0"] = float(r["log_gap"])            # the table's own eps = 0 re-score
        r["G"] = canonical_log_gap(r["T"], r["B"])   # what this panel draws
        r["ok"] = r["passes_50pct"] == "True"
    margins = _assert_canonical_epsilon(rows)

    for dup, orig in DUPLICATE_OF.items():
        a = next(r for r in rows if r["id"] == dup)
        b = next(r for r in rows if r["id"] == orig)
        assert abs(a["G"] - b["G"]) < 1e-4, f"{dup} no longer duplicates {orig}"

    mol = [r for r in rows if r["id"] not in DUPLICATE_OF]
    assert len(mol) == 5, [r["id"] for r in mol]
    for r in mol:
        assert r["id"] in DESIGN, f"unknown design {r['id']}"

    leads = [r for r in sorted(mol, key=lambda r: -r["G"]) if r["ok"]][:3]
    ids = [r["id"] for r in leads]
    assert ids == ["ISM_random_seed_42", "ISM_NOTO16_C02_noto_v2", "ISM_NOTO16_C03_foxa2"], ids
    # The three values the figure stands on, recomputed here and matched to 3 dp against
    # the numbers the author set.  T is the ranked table's own column and is unchanged by
    # the epsilon; only the gap moves.
    for r, (t, g) in zip(leads, [(1.1187, 1.404), (1.0583, 1.384), (1.0309, 1.272)]):
        assert abs(r["T"] - t) < 1e-4 and abs(r["G"] - g) < 1e-3, (r["id"], r["T"], r["G"])
    for r in mol:
        r["lead"] = r in leads
        r["imaged"] = any(r["id"] == i for i, _, _ in IMAGED)
    # Exactly one molecule fails the off-target audit, and the verdict is on its mark: an
    # open disc, the one thing an open mark means anywhere in this plot.  No row label
    # names the check, because a row label sits on an axis and names a quantity.
    bad = [r["id"] for r in mol if not r["ok"]]
    assert bad == ["ISM_NOTO16_C01_tbxta"], bad
    assert DESIGN[bad[0]][0] == "C01", DESIGN[bad[0]][0]
    assert sum(r["imaged"] for r in mol) == len(IMAGED)

    drift = attach_round_one(mol)
    # The ranked table's own row count, which the key's third line prints beside the
    # molecule count so the gap between six and five is stated rather than hidden.
    return sorted(mol, key=row_order), drift, margins, len(rows)


def row_order(r):
    """Sort key for the plot's rows: what happened to the molecule, then its name.

    The rows are not sorted by the score the x axis carries.  Round 10 sorted by log-gap,
    which put "random start 42" on the first row with the rightmost disc -- the loudest
    position in the panel -- and 0.0195 of log-gap, drawn as 0.67 mm against a 1.36 mm
    disc, was read as a rank.  The spec's standing warning is not to present the random
    start as a win, and a sort that cannot help doing so is the wrong sort.

    What the rows are sorted on instead is what the run did with each molecule: the two
    that reached an embryo, then the one that shipped and was not imaged, then the two that
    did not ship, and inside each group the label's own alphabetical order.  That rule
    cannot be read as a ranking, it puts an agent-seeded design on the first row, and it is
    the order the image grid reads in, left to right.  The near-tie it leaves on the first
    two rows is then drawn as a tie: see :func:`draw_plot`.
    """
    return (0 if r["imaged"] else 1 if r["lead"] else 2, DESIGN[r["id"]][0])


def _assert_canonical_epsilon(rows):
    """Prove the axis label, and prove the move off eps = 0 changed no conclusion.

    Three things are checked and all three are the reason the axis moved.

    1. The epsilon drawn in the label is the one :func:`canonical_log_gap` uses by default,
       and that function refuses the eps = 0 the panel used to draw.  The old axis could
       therefore never be produced by the repository's own definition.
    2. Every drawn value is that function's return, not an arithmetic lookalike written
       here.  The CSV's own ``log_gap`` column is the eps = 0 re-score and is kept only as
       the second view below.
    3. The ranking of the five distinct molecules is identical at both epsilons, and the
       margin between the top two grows rather than shrinks.  The epsilon is a choice of
       definition, so the check that matters is that no claim of the panel depends on it.
    """
    assert LOG_GAP_EPSILON == 0.1, LOG_GAP_EPSILON
    try:
        canonical_log_gap(1.0, 0.5, epsilon=0.0)
    except ValueError:
        pass
    else:                                       # pragma: no cover - the SDK guarantees it
        raise AssertionError("canonical_log_gap no longer refuses eps = 0")
    for r in rows:
        want = math.log(r["T"] + LOG_GAP_EPSILON) - math.log(r["B"] + LOG_GAP_EPSILON)
        assert abs(r["G"] - want) < 1e-12, (r["id"], r["G"], want)
        assert abs(r["G0"] - math.log(r["T"] / r["B"])) < 1e-3, (r["id"], r["G0"])
    by_new = [r["id"] for r in sorted(rows, key=lambda r: -r["G"])]
    by_old = [r["id"] for r in sorted(rows, key=lambda r: -r["G0"])]
    assert by_new == by_old, f"the epsilon reorders the designs: {by_new} vs {by_old}"
    g = sorted((r["G"] for r in rows), reverse=True)
    g0 = sorted((r["G0"] for r in rows), reverse=True)
    # Ranks 0 and 1 are one molecule and its duplicate; the first real margin is 1 to 2.
    new_margin, old_margin = g[1] - g[2], g0[1] - g0[2]
    assert new_margin > old_margin, (new_margin, old_margin)
    return new_margin, old_margin


def load_endogenous():
    """The natural windows, on this panel's axis, or a stated refusal.

    The baseline is drawn only if the re-scored file puts the windows on the *same*
    scaffold string, the same oracle checkpoint and the same SLURM job as the designs.
    Those three fields are what make the two populations comparable; the committed
    ``ranked_candidates.csv`` values fail all three and run at about a tenth of this
    activity scale, so they are not a fallback and nothing is drawn in their place.
    """
    if not os.path.exists(CSV_ENDO) or os.path.getsize(CSV_ENDO) == 0:
        return None, "endogenous re-scoring absent or empty; no baseline drawn"
    endo = list(csv.DictReader(open(CSV_ENDO)))
    des = list(csv.DictReader(open(CSV_RESCORED)))
    if not endo:
        return None, "endogenous re-scoring holds no rows; no baseline drawn"
    for field in ("scaffold", "oracle", "slurm_job"):
        one = {r[field] for r in endo} | {r[field] for r in des}
        assert len(one) == 1, f"{field} differs between the two re-scored files: {one}"
    assert endo[0]["oracle"].startswith(ORACLE_PREFIX), endo[0]["oracle"]
    assert "pIGLET14a" in endo[0]["scaffold"], endo[0]["scaffold"]
    # The second record of the AI/ML row's number, independent of the session tree.
    assert f"element {ELEMENT_BP} bp" in endo[0]["scaffold"], endo[0]["scaffold"]
    for r in endo:
        # The scatter plots T as well as the gap, so both are floats on the record.
        r["T"], r["B"] = float(r["T"]), float(r["B"])
        r["G"] = canonical_log_gap(r["T"], r["B"])
        # Two independent views of one quantity: the column the re-scoring wrote and the
        # value this build recomputes from T and B through the SDK.
        # The column is written to six decimals, so the tolerance is one rounding step.
        assert abs(r["G"] - float(r["log_gap_eps0p1"])) < 1e-5, (r["sequence_id"], r["G"])
        r["ok"] = r["passes_50pct_rule"] == "True"
    n_pass = sum(r["ok"] for r in endo)
    genes = sorted({r["name"] for r in endo})
    # The count the panel prints is the window count, and the gene count is smaller: five
    # genes contribute two windows each.  Earlier drafts printed 15, which is the gene
    # count wearing the window count's label.
    assert len(endo) == 20 and len(genes) == 15, (len(endo), len(genes))
    note = (f"endogenous baseline: {len(endo)} windows from {len(genes)} genes, "
            f"{min(r['G'] for r in endo):.3f} to {max(r['G'] for r in endo):.3f}, "
            f"{n_pass} of {len(endo)} pass the 50% off-target rule; same scaffold, "
            f"oracle and SLURM job {endo[0]['slurm_job']} as the designs")
    return (endo, n_pass), note


def attach_round_one(mol):
    """Give every molecule its round-1 point, on the same axis as its endpoint.

    Two independent views of one quantity are reconciled here: the trajectory file's last
    round against the ranked table's published value.  They are two scorings of the same
    molecule and they must agree on the log-gap.
    """
    drift = []
    for r in mol:
        label, fname, t1, b1 = DESIGN[r["id"]]
        path = os.path.join(ISM_DIR, fname)
        if os.path.exists(path):
            traj = list(csv.DictReader(open(path)))
            assert len(traj) == 100, (fname, len(traj))
            got = (float(traj[0]["target_mean"]), float(traj[0]["background_mean"]))
            assert abs(got[0] - t1) < 1e-5 and abs(got[1] - b1) < 1e-5, (fname, got)
            last = traj[-1]
            g_last = canonical_log_gap(float(last["target_mean"]),
                                       float(last["background_mean"]))
            assert abs(g_last - r["G"]) < 0.05, (r["id"], g_last, r["G"])
            drift.append((r["id"], g_last - r["G"],
                          float(last["target_mean"]) / r["T"] - 1.0))
        r["label"] = label
        r["G1"] = canonical_log_gap(t1, b1)
        r["T1"] = t1
        assert r["G1"] < r["G"], f"{r['id']}: round 1 is not below round 100"
    return drift


def _assert_open_means_fail(mol, base):
    """Prove the plot's fill carries one rule and one rule only.

    The panel draws three kinds of round mark and only two fills, so the fill has to mean
    the same thing in every row it appears in: a mark is open when its sequence's worst
    background cell type reaches half its target activity, and filled when it does not.
    One printed line, :data:`OPEN_KEY`, decodes all twenty-one open marks.

    The two populations record that rule in two different columns written months apart, so
    the check is also the one place the panel proves they are the same rule.  If a
    re-scoring ever lets a natural window pass, or a second design fails, the key is still
    true and this assertion still holds; what it refuses is a build in which some open mark
    means something else.
    """
    assert all(r["ok"] is True or r["ok"] is False for r in mol)
    opened = sorted(r["label"] for r in mol if not r["ok"])
    assert opened == ["C01"], opened
    n_open = sum(not b["ok"] for b in (base or []))
    # The guard has to be able to fire in both directions, or it is not guarding.
    assert any(r["ok"] for r in mol), "no design passes; the filled disc encodes nothing"
    return opened, n_open, len(base or [])


def reconcile_rescored(mol):
    """Check every drawn gap against the re-scoring job's own column for that molecule.

    The ranked table and the re-scored file are two runs of the same oracle on the same
    molecule, written months apart, and the panel now draws a quantity that both of them
    report.  Disagreement between them is the cheapest available check that the axis moved
    correctly rather than plausibly.
    """
    rescored = {r["sequence_id"]: r for r in csv.DictReader(open(CSV_RESCORED))}
    out = []
    for r in mol:
        other = rescored[r["id"]]
        d = r["G"] - float(other["log_gap_eps0p1"])
        assert abs(d) < 1e-3, (r["id"], r["G"], other["log_gap_eps0p1"])
        out.append((r["id"], d))
    return out


def verify_run_facts():
    """Check every drawn run number against the session tree, when the tree is present."""
    if not os.path.isdir(SESSION_DIR):
        return f"session tree absent ({SESSION_DIR}); run numbers taken from RUN"
    import json
    import re
    cost = json.load(open(f"{SESSION_DIR}/cost_breakdown.json"))
    assert "ESTIMATED per-role" in cost["attribution_note"], "cost flag changed; re-read it"
    # THE TURN COUNTS ARE NOT DRAWN ANY MORE AND THIS CHECK NO LONGER GUARDS A STRING.
    # What it guarded was circular: the panel printed a number taken from
    # ``cost_breakdown.json`` and this line compared it with the same file, so it could
    # not fail.  :func:`verify_turn_counts` replaces it with a check that can.
    for key, turns, _ in RUN:
        got = cost["per_role"][ROLE_JSON_KEY[key]]["turns"]
        assert got == turns, f"{key}: cost_breakdown says {got} turns, RUN carries {turns}"
    bio = json.load(open(f"{SESSION_DIR}/biologist_report.json"))
    assert len(bio["candidates"]) == 15, len(bio["candidates"])
    assert (bio["celltype"], bio["timepoint"]) == ("notochord", "16hpf"), bio["celltype"]
    # THE THREE SEED GENES THE BIOLOGIST'S CARD NOW PRINTS, checked in both directions.
    # Every candidate the role returned is a TSS-proximal window, which is what the card
    # calls them; the C-series design ids carry the gene they were optimised from; and
    # the card's pairs are those ids' own genes in the plot's own row-label order.
    assert {c["source"] for c in bio["candidates"]} == {"tss_proximal"}, bio["candidates"]
    genes = [c["gene"] for c in bio["candidates"]]
    pairs = seed_pairs()
    assert len(pairs) == 3, pairs
    for row, gene in pairs:
        # The C-number is a word of the name: "C02 v2", or the author's "noto_C02".
        ids = [k for k, v in DESIGN.items() if row in v[0].replace("_", " ").split()]
        assert len(ids) == 1, (row, ids)
        assert f"_{gene}" in ids[0], (
            f"the biologist's card pairs {row} with {gene}, which is not the gene in "
            f"{ids[0]!r}")
        assert gene in genes, f"{gene} is not one of the biologist's own 15 candidates"
    # The stage the oracle scored at, which the middle tag prints beside the oracle's name.
    assert DESIGN_STAGE.replace(" ", "") == bio["timepoint"], (DESIGN_STAGE, bio["timepoint"])
    ism = json.load(open(ISM_INPUT))
    # The round count the AI/ML card prints, and the quantity the x axis carries.
    assert ism["max_iterations"] == N_ROUNDS, ism["max_iterations"]
    # The objective the AI/ML card now names.  The run optimised ``log_gap``; the y axis
    # of the plot under the card is that quantity, written out as its own arithmetic and
    # titled ``specificity``, and the card uses the axis's word so the panel has one name
    # for one thing.  A run that optimised anything else fails here rather than printing
    # an objective it did not have.
    assert ism["objective_mode"] == "log_gap", ism["objective_mode"]
    assert YLABEL.startswith("specificity:") and "ln(T" in YLABEL, YLABEL
    _res = dict((k, r) for k, _, r in RUN)

    def _line(key):
        """One role's result as one string, whether it is set on one line or two."""
        r = _res[key]
        return r if isinstance(r, str) else " ".join(r)

    # The card names the objective in the axis's own word, and it names the quantity the
    # author's heat map above it is coloured by.  Both are one string here, because the
    # card sets it over two lines.
    aiml_line = _line("aiml")
    assert "specificity" in aiml_line and "per base" in aiml_line, aiml_line
    assert f"{N_ROUNDS} rounds" in aiml_line, aiml_line
    # What T and B stand for in the axis label: one target track, many background.
    meta = json.load(open(f"{SESSION_DIR}/ml_prediction_report.json"))["meta"]
    ml = meta["model"]
    assert ml["n_target_tasks_at_notochord_16hpf"] == N_TARGET, ml
    assert ml["n_background_tasks_at_16hpf"] == N_BACKGROUND, ml
    assert N_TARGET == 1 and N_BACKGROUND > 4, (N_TARGET, N_BACKGROUND)
    # The AI/ML row's own fact.  Two independent records of it: the run's meta block and
    # the scaffold string that both re-scored files carry.
    assert meta["element_length_bp"] == ELEMENT_BP, meta["element_length_bp"]
    assert meta["celltype"] == "notochord" and meta["objective"] == "log_gap", meta
    # The comp biologist's result line: one blocking issue in round 1, none in the end.
    r1 = json.load(open(f"{SESSION_DIR}/interpretation_report.round_1.json"))
    assert r1["has_blocking_issues"] and len(r1["blocking_issues"]) == 1, r1["blocking_issues"]
    issue = r1["blocking_issues"][0]
    assert (issue["type"], issue["sequence_id"]) == (BLOCKED_TYPE, BLOCKED_ID), issue
    assert "poly-T homopolymer" in issue["description"], issue["description"]
    last = json.load(open(f"{SESSION_DIR}/interpretation_report.json"))
    assert not last["has_blocking_issues"], last["blocking_issues"]
    assert REVISED_ID in DESIGN and BLOCKED_ID not in DESIGN
    # "v1 blocked" on the comp biologist's card: the blocked molecule and the molecule
    # that shipped are two versions of one design, and the plot draws the second.
    assert REVISED_ID == BLOCKED_ID + "_v2", (BLOCKED_ID, REVISED_ID)
    comp_line = _line("comp")
    assert ("v1 poly-T cut" in comp_line) == COMP_V1_ON, comp_line
    # "cut" is a stronger word than "blocked" and the run has to support it: the revision
    # note records the substitution that removed the homopolymer, and the molecule that
    # shipped is under the synthesis threshold the run itself set.
    rev = next(s for s in last["per_sequence"] if s["id"] == REVISED_ID)
    note = rev.get("revise_note", "")
    assert "poly-T" in note and "->" in note, note
    poly_bp = int(re.search(r"(\d+)-bp poly-T", note).group(1))
    assert poly_bp == len(re.search(r"\b(T{4,})\b", note).group(1)), (poly_bp, note)
    thr = last["provenance"]["thresholds"]["homopolymer_synth_threshold_bp"]
    longest = rev["qc_score"]["longest_homopolymer"]
    assert poly_bp > thr > longest, (poly_bp, thr, longest)
    # The card hands a version over, and the row label that carries it has to be the one
    # the plot, the shipped list and the photograph all set.  Without this, the card could
    # say "v2 shipped" over three columns that say "C02".
    # With no version on the card (COMP_V1_ON off) the row label need not carry one.
    assert DESIGN[REVISED_ID][0].endswith(" v2") or not COMP_V1_ON, DESIGN[REVISED_ID]
    # The motif count the comp biologist's line draws, and the molecule it belongs to.
    scan = {s["id"]: s["motif_scan"] for s in last["per_sequence"]}
    mine = scan[MOTIF_ID]
    assert mine["method_used"] == "genuine_cisbp_pwm_scan", mine.get("method_used")
    assert "CisBP" in mine["db_used"], mine["db_used"]
    fam = mine["per_family"]
    assert fam["total_hits"] == MOTIF_HITS, (MOTIF_ID, fam["total_hits"])
    assert fam["n_unique_tfs_at_p1e4"] == MOTIF_TFS, (MOTIF_ID, fam["n_unique_tfs_at_p1e4"])
    assert len(fam["all_tfs_detected"]) == MOTIF_TFS, fam["all_tfs_detected"]
    assert sum(fam["per_tf_counts"].values()) == MOTIF_HITS, fam["per_tf_counts"]
    # THE TWO NAMES ON THE CARD ARE READ OUT OF THE REPORT, NOT TYPED INTO IT.  The
    # driver families are the curated ones this run scans for, which are the entries of
    # ``per_family`` that carry a TF list; the names the card prints are every TF that
    # hit one of them.  If a re-run finds a third driver, or a different one, the card
    # fails the build instead of printing a stale pair.
    drivers = [tf for k, v in fam.items() if isinstance(v, dict) and "TFs" in v
               for tf, _ in v["TFs"]]
    assert drivers, fam
    assert all(d in comp_line for d in drivers), (drivers, comp_line)
    named = [w.strip(",") for w in comp_line.split() if w.strip(",") in set(drivers)]
    assert named == drivers, (named, drivers)
    # The card calls them drivers, so the report has to agree that that is what they are.
    warn = " ".join(rev["qc_score"]["warnings"])
    assert f"{len(drivers)} driver-family hits" in warn, warn
    for d in drivers:
        assert d in warn, (d, warn)
    assert set(drivers) <= set(fam["all_tfs_detected"]), (drivers, fam["all_tfs_detected"])
    assert len(drivers) < MOTIF_TFS, (drivers, MOTIF_TFS)
    # 70 is not this molecule's number anywhere in the run: it belongs to three endogenous
    # windows.  The check names them, so a future edit cannot quietly put 70 back.
    at70 = sorted(k for k, v in scan.items()
                  if v["per_family"].get("total_hits") == 70)
    assert at70 == ["NOTO16_C03_foxa2", "NOTO16_C08_sox9a", "NOTO16_C12_col11a1b"], at70
    return ("session tree checked: turns, candidates, goal, round-1 points, "
            f"{N_TARGET} target / {N_BACKGROUND} background tracks, "
            f"1 round-1 blocking issue ({BLOCKED_TYPE}) on {BLOCKED_ID}: a {poly_bp} bp "
            f"poly-T over a {thr} bp synthesis threshold, cut to {longest} bp in "
            f"{REVISED_ID} -> none at the end, "
            f"{MOTIF_HITS} CisBP hits from {MOTIF_TFS} TFs on {MOTIF_ID}, of which "
            f"{len(drivers)} in a curated driver family ({', '.join(drivers)}), which is "
            "what the comp biologist's card names "
            f"(70 hits is {', '.join(at70)}, all endogenous)")


#: The file the turn counts are recounted FROM, which is not the file they came from.
TOOL_CALLS = f"{SESSION_DIR}/tool_calls.jsonl"


def verify_turn_counts(fig):
    """Recount the run's turns from the tool log, and refuse to print any of them.

    WHY NO COUNT IS DRAWN.  The author, 2026-10-27: "what about the 44 turns?  (No need to
    show the turn numbers...)"  The orchestrator's 44 is the one that prompted it and the
    one that could not be checked: it exists only in ``cost_breakdown.json``, the build
    compared it with that same file, and an independent recount of ``tool_calls.jsonl``
    reaches 24.  The other three recount exactly.

    Dropping only the bad one would have been worse than dropping all four.  Three
    verified counts printed beside one unverifiable one invite a reader to trust the set,
    and a strip that keeps three of four reads as a complete accounting when it is not.
    All four come off the page; all four stay in the provenance record with their status.

    TWO THINGS THIS ASSERTS, AND BOTH CAN FAIL.  First, the recount has to be available:
    the tool log has to exist and hold tool_start rows for the three sub-agents, so the
    record's "recounted exactly" is a measurement and not a memory.  Second, nothing drawn
    on the panel may carry a turn count.  The second is the guard the page needs and it
    was negative-tested: putting ``", 44 turns"`` back on the orchestrator's card stops
    the build here.

    Returns ``(recount, note)``.
    """
    import json
    import re
    drawn = [t.get_text() for t in fig.findobj(matplotlib.text.Text)
             if re.search(r"\d+\s*turns?\b", t.get_text())]
    assert not drawn, f"a turn count is printed on the panel: {drawn}"
    if not os.path.isfile(TOOL_CALLS):
        return None, f"tool log absent ({TOOL_CALLS}); no recount available"
    rows = [json.loads(line) for line in open(TOOL_CALLS, encoding="utf-8") if line.strip()]
    starts = [r for r in rows if r.get("event") == "tool_start"]
    assert starts, f"{TOOL_CALLS} holds no tool_start rows"
    recount = {}
    for r in starts:
        role = r.get("agent_role") or "orchestrator"
        recount[role] = recount.get(role, 0) + 1
    cost = json.load(open(f"{SESSION_DIR}/cost_breakdown.json"))
    out = []
    for key, turns, _ in RUN:
        got = recount.get(ROLE_JSON_KEY[key])
        assert got is not None, (
            f"{key} has no rows in the tool log; the recount cannot be made")
        out.append((key, turns, got))
    # The three sub-agents have to recount exactly.  If one of them ever stops agreeing,
    # the record's claim about them is wrong and this says so.
    off = [(k, c, g) for k, c, g in out if k != "orchestrator" and c != g]
    assert not off, f"a sub-agent's turn count no longer recounts: {off}"
    return out, ("turns recounted from the tool log: "
                 + "; ".join(f"{LABEL[k]} {c} in cost_breakdown, {g} recounted"
                             + ("" if c == g else "  <- UNVERIFIABLE")
                             for k, c, g in out))


def verify_imaging_facts():
    """Check the replication line under the grid against the manuscript's own Methods.

    The imaging stage is *read* out of Methods rather than typed here, and the third tag
    prints what this function returns.  Until round 12 the only stage in the panel was the
    design target, "16 hpf" on the orchestrator line, and the four photographs beside it
    are of 2 dpf animals with a pigmented lens and an inflated yolk.  The panel dated its
    own photographs wrong by about 32 hours, and a zebrafish reader reads the stage off the
    embryo before any caption.  Parsing it means Methods and the figure cannot drift.
    """
    import re
    tex = open(METHODS_TEX).read()
    for want in ("Tol2", "F0 mosaic", "48 to 53"):
        assert want in tex, f"methods.tex no longer states {want!r}; re-read the cohort"
    m = re.search(r"in one window at (\d+) to (\d+)\\,hpf", tex)
    assert m, "methods.tex no longer states the imaging window in the parsed form"
    stage = f"{m.group(1)}–{m.group(2)} hpf"
    # The commitment the middle tag has to keep: the checkpoint is named beside a reported
    # activity, because two zebrafish checkpoints exist and activities do not transfer.
    flat = " ".join(tex.split())
    assert "do not transfer between the two" in flat, "methods.tex dropped the two-checkpoint"
    assert "Zebrahub" in tex or "zebrahub" in tex, "methods.tex no longer names Zebrahub"
    assert "We draw\nno comparison" in tex or "draw no comparison" in tex.replace("\n", " ")
    # What the control arm is, which the panel prints on the control's own row and which
    # the micrograph manifest's inferred construct id gets wrong.  Methods orders seven
    # plasmids: five carry a designed element and two carry a tbxta control element, so the
    # control is not one of the five designs and binds to no row of the plot.
    assert "tbxta} control element" in flat or "tbxta control element" in flat, (
        "methods.tex no longer records the tbxta control arm; the grid's first row names it")
    # The three parts the wet-lab column names under the author's construct glyph, in the
    # order Methods assembles them.  The glyph draws three objects and this names those
    # three; the 6 bp leader and the SV40 polyadenylation signal are drawn nowhere and
    # named nowhere.
    where = [flat.find(s) for s in (f"{ELEMENT_BP}" + r"\,bp element", "minimal promoter",
                                    "mNeonGreen")]
    assert -1 not in where and where == sorted(where), (
        f"methods.tex no longer assembles the construct as {WET_PARTS} in that order: "
        f"{where}")
    assert WET_PARTS[0].startswith(str(ELEMENT_BP)) and "promoter" in WET_PARTS[1], WET_PARTS
    # n per construct is the thing the panel refuses to guess.  If Methods ever records it,
    # this build must stop printing "n not recorded".
    assert "embryos per construct" not in tex, "Methods now records n; update the line"
    # The wet-lab column prints this, so Methods has to carry it.  Methods writes the
    # noun in the singular -- "every embryo is an F0 mosaic" -- and the column writes it
    # of three embryos, so the stem is what is checked.
    for part in ("Tol2", "F0 mosaic"):
        assert part in flat, f"methods.tex no longer states {part!r}"
    assert all(w.rstrip("s,") in flat for w in WET_MOSAIC.split()), WET_MOSAIC
    return stage, (f"methods.tex checked: Tol2 F0 mosaics, imaged at {stage}, no "
                   "control/design comparison drawn, n per construct still unrecorded")


# ------------------------------------------------------------------- the microscopy
def load_micro():
    """Read the author's six micrographs, and prove every one is the published file.

    The images are the bottom-right block of the author's own hand-assembled Figure 1,
    extracted from that PDF with ``pdfimages`` and never touched since.  ``manifest.json``
    records each one's construct, channel, grid cell, pixel size and SHA-256, and records
    that the extraction applied no colour conversion, inversion, rescaling, gamma, per-tile
    stretch, crop, downsampling or lossy recompression.

    Three independent things are checked before a pixel is drawn, because "unmodified" is a
    claim the panel makes on the page and a claim has to be testable:

    1. **The bytes.** Every file's SHA-256 is recomputed and compared with the manifest, so
       an edited, re-saved or swapped image fails the build rather than printing.
    2. **The role.** The construct and the channel of each file are read from the manifest
       and checked against :data:`IMAGED`, so a file cannot be drawn under the wrong name
       or in the wrong row.
    3. **The pairing, from the pixels alone.** :func:`_assert_frames_pair` re-derives which
       mNeonGreen frame belongs to which merge frame by correlation, over all three of the
       author's rows, and refuses a build whose recorded pairing is not the answer.

    Returns ``{filename: (rgb array, manifest entry)}``.
    """
    import hashlib
    import json
    man = json.load(open(MICRO_MANIFEST, encoding="utf-8"))
    # The manifest's own statement about itself, asserted rather than read past.  If a
    # future extraction ever does apply a step, this is where the panel finds out.
    assert man["losslessness"]["verified"] is True, man["losslessness"]
    not_done = {s.lower() for s in man["losslessness"]["no_processing_applied"]}
    for step in ("inversion", "rescaling", "gamma", "per-tile percentile stretch",
                 "cropping", "downsampling", "colour conversion"):
        assert step in not_done, f"the manifest no longer certifies {step!r}: {not_done}"

    out = {}
    for name, meta in man["images"].items():
        path = os.path.join(MICRO_DIR, name)
        raw = open(path, "rb").read()
        got = hashlib.sha256(raw).hexdigest()
        assert got == meta["sha256"], (
            f"{name} is not the file the manifest describes: sha256 {got[:16]} against "
            f"{meta['sha256'][:16]}.  These are the author's own micrographs; the panel "
            "will not draw an image it cannot prove is unedited")
        assert len(raw) == meta["bytes"], (name, len(raw), meta["bytes"])
        a = mpimg.imread(path)[..., :3]
        assert a.shape[:2] == (meta["height_px"], meta["width_px"]), (name, a.shape)
        out[name] = (a, meta)

    for did, merge, sig in IMAGED:
        for nm, want_chan in ((merge, "brightfield"), (sig, "mNeonGreen")):
            meta = out[nm][1]
            assert meta["channel"] == want_chan, (nm, meta["channel"], want_chan)
            assert meta["construct"] == did, (nm, meta["construct"], did)
        assert out[merge][1]["row"] == out[sig][1]["row"], (merge, sig)
        assert (out[merge][1]["column"], out[sig][1]["column"]) == (1, 2), (merge, sig)
    # The control row, which the panel names by its ROLE and by the gene in its own
    # recorded label, never by the manifest's inferred construct id.  That id is
    # ``ISM_NOTO16_C01_tbxta``, which is a design the plot already draws as C01; the
    # control arm is a tbxta element and not one of the five designs, which is what
    # ``methods.tex`` records and what :func:`verify_imaging_facts` reads.  The manifest
    # flags the conflation itself, and the build requires the flag to still be there.
    for nm, want_chan in ((CONTROL[1], "brightfield"), (CONTROL[2], "mNeonGreen")):
        meta = out[nm][1]
        assert meta["channel"] == want_chan, (nm, meta["channel"], want_chan)
        assert meta["role"] == "control", (nm, meta["role"])
        assert meta["construct_name_is_inferred"] is True, (
            f"{nm} no longer flags its construct name as a reading; this panel prints the "
            "role and the gene for exactly that reason")
        assert "tbxta" in meta["label_in_original"].lower(), meta["label_in_original"]
    assert (out[CONTROL[1]][1]["column"], out[CONTROL[2]][1]["column"]) == (1, 2)
    # The grid draws the author's own row order, and the order is read back from the
    # manifest rather than trusted to the table above.
    rows = [out[m][1]["row"] for _, m, _ in GRID_ROWS]
    assert rows == sorted(rows) == [1, 2, 3], (
        f"the grid draws rows {rows} of the author's plate")
    _assert_real_micro(out, man)
    _assert_frames_pair(out)
    return out, man


#: Blobs already resolved and verified this build, keyed on the blob id, so a 5 MB file is
#: fetched and hashed once and not once per manifest that names it.
_SOURCE_OK: dict = {}


def source_pdf(man, who):
    """The file a manifest's art was cut FROM, resolved from git and verified by content.

    Returns the PDF's bytes, or ``None`` for a manifest that pins nothing.

    THE ROOT IS A BLOB ID, NOT A PATH, AND TWO OVERWRITES IN ONE DAY ARE WHY.  On
    2026-10-28 the author's hand-assembled figure was replaced twice at its canonical
    path: an Overleaf round-trip re-exported it with the scale-bar text flattened into an
    image, and hours later a built composite was installed over the same path.  Neither
    announced itself.  A manifest that names a path records where a file was, which is a
    fact with a short life; a blob id records WHICH BYTES, which nothing can repoint.

    What the panel needs this file for is not decoration.  :func:`plate_scale` re-derives
    the author's own 500 um bar from it on every build, so the wrong bytes are a wrong
    measurement that goes on looking reasonable.  The flattened re-export is the sharp
    case: it holds the same six micrographs at the same pixel sizes and differs only in
    that the bar is no longer text.

    Three ways this fails and each says which: the repository is not there, the blob is
    not in it, or the bytes are not the ones the manifest was written against.
    """
    import hashlib
    import subprocess
    blob = man.get("source_pdf_blob")
    if not blob:
        # A manifest that pins nothing, which is the concept cartoon's.  Its glyphs still
        # carry their own digests and :func:`load_cartoon` checks every one of them; what
        # is absent is only the second check on the root they were cut from.
        return None
    if blob in _SOURCE_OK:
        return _SOURCE_OK[blob]
    repo, want = man["source_pdf_repo"], man["source_pdf_sha256"]
    assert os.path.isdir(os.path.join(repo, ".git")), (
        f"{who}: the provenance root is pinned in {repo}, which is not a git repository "
        "here.  It holds the author's hand-assembled figure, and every piece of their "
        "art on this panel was cut from it")
    r = subprocess.run(["git", "-C", repo, "cat-file", "blob", blob],
                       capture_output=True)
    assert r.returncode == 0 and r.stdout, (
        f"{who}: blob {blob[:12]} is not in {repo}.\n  It is the author's figure as "
        f"commit {man.get('source_pdf_commit', '?')} left it.  A shallow clone or a "
        "pruned object store would do this; fetch the history rather than repointing the "
        "pin")
    got = hashlib.sha256(r.stdout).hexdigest()
    assert got == want, (
        f"{who}: blob {blob[:12]} hashes to {got[:16]} and the manifest was written "
        f"against {want[:16]}.\n  A blob id is content-addressed, so these cannot "
        "disagree unless the manifest itself was edited")
    _SOURCE_OK[blob] = r.stdout
    return r.stdout


def _assert_real_micro(frames, man):
    """Prove the microscopy is the author's own, and that no mock-up can reach the page.

    The AI mock-ups live under ``figures/Fig_lab_validation/imagegen/`` and must never
    appear in a published figure, so the substring is refused in every path this module
    defines as well as in every path it reads.  The positive half of the guarantee is the
    manifest: every drawn frame came out of the author's own figure PDF, which is named
    here and checked against what each image record says it came from.
    """
    src = man["source_pdf"]
    assert os.path.basename(src) == "Fig_agent_architecture.pdf", src
    # The root is verified by CONTENT, once per build, before a pixel is read off it:
    # see :func:`source_pdf` for the identity swap that made the name alone insufficient.
    source_pdf(man, "the micrograph manifest")
    paths = [os.path.join(MICRO_DIR, n) for n in frames]
    const = [v for k, v in globals().items()
             if isinstance(v, str) and not k.startswith("__") and "/" in v]
    for p in list(paths) + const + [src]:
        assert "imagegen" not in str(p), f"AI mock-up path reached the builder: {p}"
    for _, meta in frames.values():
        assert meta["source_pdf"] == src, (meta["source_pdf"], src)


def _assert_frames_pair(frames):
    """Check each merge frame is stacked over its own mNeonGreen frame, from the pixels.

    A merge frame carries the same fluorescence as its mNeonGreen frame, so the green
    excess of the merge correlates with its own partner far better than with any other.
    The test is that the recorded partner is the unique column maximum, and it runs over
    all three of the author's rows, so it has three answers to get right rather than two.
    """
    def sig(a, merge):
        g = a[..., 1] - 0.5 * (a[..., 0] + a[..., 2]) if merge else a[..., 1]
        g = g[:390, :747]
        g = g.reshape(39, 10, 83, 9).mean(axis=(1, 3))
        return (g - g.mean()) / (g.std() + 1e-9)

    want = {m: s for _, m, s in GRID_ROWS}
    greens = sorted(want.values())
    assert len(greens) == 3, greens
    for m, s_want in want.items():
        r = {s: float((sig(frames[m][0], True) * sig(frames[s][0], False)).mean())
             for s in greens}
        best = max(r, key=r.get)
        assert best == s_want, f"{m} pairs with {best}, not {s_want}: {r}"


#: The box a common notochord crop would use, as fractions of the frame: the trunk and
#: tail, posterior to the yolk, in all three embryos.  Nothing is drawn with it.  It exists
#: so that :func:`measure_crop_refusal` can measure what the crop the round-17 review
#: allowed would cost, on every build, rather than leaving the refusal as an opinion.
CROP_BOX = (0.42, 1.00, 0.00, 0.72)
#: What counts as a bright pixel of the mNeonGreen channel for that measurement.  It is a
#: measuring threshold and never a display one: no tile is thresholded.
CROP_BRIGHT = 0.25
#: The least the three units' retained shares may spread before the refusal has to be
#: argued again.  The refusal rests on the spread and not on the level.
CROP_SPREAD_FLOOR = 1.3


def measure_crop_refusal(frames):
    """Measure what one common notochord crop would keep of each unit's own signal.

    The round-17 review allowed a larger crop for the fluorescence row if the intensity
    mapping were untouched and the box marked on the merge.  The intensity mapping is the
    easy half; the hard half is that a crop is a selection, and a selection has to fall
    the same way on every unit being compared or it is a thumb on the scale.

    The three embryos differ in posture -- the control and C02 express along a dorsal line
    and down the ventral trunk, random start 42 in a scattered band across the middle of
    its frame -- so one box keeps very different shares of the three.  This function
    returns those shares and asserts they still spread, because the printed sentence that
    refuses the crop is that measurement and may not drift from it.
    """
    x0, x1, y0, y1 = CROP_BOX
    out = []
    for did, _, sig in GRID_ROWS:
        g = frames[sig][0][..., 1]
        h, w = g.shape
        m = g > CROP_BRIGHT
        sub = m[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        label = CONTROL_ROW_NAME if did == "control" else DESIGN[did][0]
        out.append((label, float(sub.sum()) / max(int(m.sum()), 1)))
    shares = [v for _, v in out]
    assert max(shares) / min(shares) >= CROP_SPREAD_FLOOR, (
        f"one common crop now keeps {min(shares):.0%} to {max(shares):.0%} of the three "
        "units' bright pixels; the panel's printed reason for refusing the crop no longer "
        "holds and the decision has to be argued again")
    return out


#: How the yolk anchor is found, and the bounds every frame's answer has to fall inside.
#:
#: The specimen is darker than the field in all three brightfield frames, so the mask is a
#: step below the frame's own 90th percentile rather than a level chosen here: the three
#: field levels run 0.816, 0.722 and 0.576 and no single threshold separates specimen from
#: field in all three.
YOLK_STEP = 0.10
#: The opening that removes the speckle the field carries, in pixels of the author's frame.
YOLK_OPEN = 7
#: The ring is drawn at this fraction of the inscribed radius.
#:
#: Round 20 drew it at 0.30, a dot at the centre of the yolk, and the review found the
#: defect that follows from a dot: "the circles sit inside dark yolk centers while
#: conspicuous green crescents lie along the yolk margins.  Those crescents can still be
#: mistaken for reporter expression."  That is measured and it is right.  The brightest
#: 0.1 per cent of green sits at a median 1.02, 1.23 and 1.17 inscribed radii from the
#: anchor in the three frames: on the rim, not in the middle, and a mark at 0.30 says
#: nothing about where the rim is.
#:
#: At 0.95 the ring is the measured extent of the largest circle that fits inside the
#: specimen, so a reader can see which green lies on the yolk and which lies away from it.
#: It is still not a traced outline of the yolk and the panel does not call it one: it is
#: the inscribed circle, which at 2 dpf is the yolk ball.
YOLK_RING_FRAC = 0.95
#: Bounds on the anchor, as fractions of the frame.  A 2 dpf embryo on these plates lies
#: head-left with the yolk anterior and ventral, and the yolk is by a wide margin the
#: thickest part of it.  Measured: radius 0.258 to 0.294 of frame height, centre x 0.262 to
#: 0.404 and centre y 0.491 to 0.532.  The bounds are wide enough to be a check on the
#: method rather than a restatement of its three answers, and tight enough that an anchor
#: landing on the trunk, the tail or the head fails the build.
YOLK_BOUNDS = dict(r=(0.22, 0.45), x=(0.12, 0.60), y=(0.28, 0.78))
#: The most of the yolk's INTERIOR that may be bright signal, as a share of the pixels
#: inside :data:`YOLK_CORE` of the inscribed radius.  Round 20 asked this of the mark's own
#: patch, which is the right question for a dot at the centre and the wrong one for a ring
#: at the rim.  What the panel needs is that the thing it rings is not reporter signal:
#: measured 0.20, 0.22 and 0.00 per cent in the three units.
YOLK_CLEAN = 0.02
#: The fraction of the inscribed radius that counts as the yolk's interior, for both of
#: the checks behind the printed line.  The rim is where the bright pixels are, so the
#: interior has to stop short of it.
YOLK_CORE = 0.60
#: The least the yolk's interior may out-glow the frame it sits in, as a ratio of mean
#: green.  It is the measured basis for what the panel prints about the yolk: "diffuse
#: signal".  The three units give 1.14, 1.60 and 1.38, which is a faint haze and is the
#: whole of what the pixels support.  ROUND 28 stopped the line at that: the mechanism
#: behind the glow is not measured anywhere in this work.
#:
#: What this check also forbids is the stronger claim the spec carries, that the yolk "is
#: the brightest object in both frames".  AS ACQUIRED it is not: the interior's 99.5th
#: percentile of green runs 0.217, 0.180 and 0.051 against 0.871, 0.310 and 0.137 for the
#: whole frame.  That claim was true of the round-16 display, which raised a p98 floor
#: through a 0.30 gamma, and it went when the display did.  :func:`measure_yolks` prints
#: both numbers so the panel cannot drift back to a sentence its own pixels refuse.
YOLK_GLOW = 1.05


def yolk_anchor(merge):
    """Where the yolk is in one brightfield frame: the centre of the embryo's widest part.

    The question has one answer and no free parameter that bears on the result: mask the
    specimen, keep its largest connected component, and take the maximum of the distance
    transform, which is the centre of the largest circle that fits inside the silhouette.
    At 2 dpf, lying laterally, that is the yolk ball.

    What this is NOT is a reading of the green channel.  Round 18 tried that and it put the
    anchor on the control's dorsal expression line, because the control's reporter signal
    is six times brighter than random start 42's: an anchor taken from the fluorescence is
    an anchor taken from the claim under test.  The brightfield carries the anatomy and
    carries no reporter.

    Returns ``(x px, y px, inscribed radius px)``.
    """
    from scipy import ndimage as ndi
    grey = merge.mean(axis=2)
    mask = grey < np.percentile(grey, 90) - YOLK_STEP
    mask = ndi.binary_fill_holes(ndi.binary_opening(mask, np.ones((YOLK_OPEN,) * 2)))
    lab, n = ndi.label(mask)
    assert n, "no specimen found in the brightfield frame"
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    dt = ndi.distance_transform_edt(lab == int(np.argmax(sizes)) + 1)
    yy, xx = np.unravel_index(int(np.argmax(dt)), dt.shape)
    return int(xx), int(yy), float(dt[yy, xx])


def measure_yolks(frames):
    """One anchor per unit, with every bound checked and the printed line proved.

    Two things are measured on the mNeonGreen frame, and the panel prints one word that
    rests on both.

    1. **The interior is not reporter signal.**  At most :data:`YOLK_CLEAN` of the pixels
       inside :data:`YOLK_CORE` of the inscribed radius are bright, so what the ring
       encloses is not the puncta the reader is being asked to separate from it.
    2. **The interior glows anyway.**  Its mean green is at least :data:`YOLK_GLOW` times
       the whole frame's, in every unit.  That is the measurement behind "diffuse
       signal", and it is as far as these pixels go: WHY the yolk glows is not measured
       anywhere in this work, so the panel no longer names a mechanism for it.  See
       :data:`MICRO_YOLK`.

    What is deliberately NOT asserted, because it is false of these pixels, is that the
    yolk is the brightest object in the frame.  The returned record carries the two
    percentiles that refuse it and :func:`main` prints them.
    """
    out = []
    for did, merge_png, sig_png in GRID_ROWS:
        m = frames[merge_png][0]
        h, w = m.shape[:2]
        x, y, r = yolk_anchor(m)
        label = CONTROL_ROW_NAME if did == "control" else DESIGN[did][0]
        got = dict(r=r / h, x=x / w, y=y / h)
        for k, (lo, hi) in YOLK_BOUNDS.items():
            assert lo <= got[k] <= hi, (
                f"{label}: the yolk anchor's {k} is {got[k]:.3f}, outside {(lo, hi)}.  "
                "The largest circle inside this specimen is not where a 2 dpf yolk is, so "
                "the panel will not print an anatomical name on it")
        g = frames[sig_png][0][..., 1]
        yy, xx = np.ogrid[:h, :w]
        core = g[(yy - y) ** 2 + (xx - x) ** 2 <= (YOLK_CORE * r) ** 2]
        share = float((core > CROP_BRIGHT).mean())
        assert share <= YOLK_CLEAN, (
            f"{label}: {share:.1%} of the yolk's interior is bright mNeonGreen; the ring "
            "would enclose the signal it exists to separate itself from")
        glow = float(core.mean()) / float(g.mean())
        assert glow >= YOLK_GLOW, (
            f"{label}: the yolk's interior carries {glow:.2f}x the frame's mean green, "
            f"under the {YOLK_GLOW}x that makes 'diffuse signal' a measurement")
        # The claim the panel may NOT make, measured so it cannot come back.
        bright = (float(np.percentile(core, 99.5)), float(np.percentile(g, 99.5)))
        out.append((label, x, y, r, got, share, glow, bright))
    return out


def _assert_as_acquired(drawn, name, frames):
    """Refuse any tile whose pixels are not element-for-element the author's file.

    This is the check behind the line the panel prints.  ``drawn`` is the array handed to
    ``imshow``; it has to be the array :func:`load_micro` read, with its own shape, its own
    three channels and its own values.  Anything that re-ranges, inverts, crops, converts
    to grey or applies a gamma changes at least one of those, so the comparison catches a
    step that a future edit adds without also editing this function.

    It is a comparison against the loaded array rather than a re-read of the file, so it
    also fails when a step is applied in place.
    """
    want = frames[name][0]
    assert drawn.shape == want.shape, f"{name}: drawn {drawn.shape}, file {want.shape}"
    assert drawn.shape[2] == 3, f"{name}: the tile is not RGB any more: {drawn.shape}"
    assert np.array_equal(drawn, want), (
        f"{name}: the drawn pixels are not the author's.  Real experimental data goes on "
        "the page as it was acquired")
    return float(drawn.min()), float(drawn.max())



# ---------------------------------------------------------------------- the blocks
def block(fig, x_in, y_in, w_in, h_in, z=3):
    """A bare axes whose data coordinates are inches measured down from its top-left."""
    ax = ax_at(fig, x_in, y_in, w_in, h_in)
    ax.set_xlim(0, w_in)
    ax.set_ylim(h_in, 0)
    ax.set_facecolor("none")
    ax.set_zorder(z)
    return ax


# ------------------------------------------------------------------------- glyphs
# Nothing is drawn here any more.  A balloon with two lines in it stood for the
# orchestrator through round 18, because the glyph was chosen for the PERSONA and the old
# panel a has no persona icon for the agent that runs the three biology columns.  Round 19
# chooses each glyph for the OBJECT the role handed on instead, and the author drew all
# four of those: see :data:`ROLE_CARTOON`.  A glyph drawn here beside the author's own art
# was a second vocabulary for one idea, and there is no longer one.


# ------------------------------------------------------------------ the author's cartoons
#: ROUND 19 reads ``assets/CARTOON_GUIDE.md``, which exists in this tree now and did not
#: in round 18.  Its section "If you are building panel c" names the author's own parts for
#: this panel and the choice below follows it where it can and departs from it where the
#: departure is measured:
#:
#: * ``run_strip_4cards`` / ``runcard_1``..``runcard_4``.  The guide puts these above the
#:   validation read-outs and that is where the strip now stands.  The cards themselves are
#:   NOT placed: each is 120 x 84 pt carrying five to eight lines of the author's own body
#:   text, and four of them across 170 mm set that text at about 2.5 pt.  What is reused is
#:   the author's arrangement -- four stages, left to right, joined by solid arrows that
#:   mean "then" -- with the author's own glyph for each stage and this panel's own type.
#: * ``pareto_scatter`` and ``shipped_list``.  Not placed, and this is the one real
#:   departure from the guide.  The scatter is the author's picture of the same five
#:   molecules the plot draws, at eps = 0 on its y axis, with two of its seven markers
#:   labelled; the guide itself says "a rebuilt panel must print a key".  Drawing it beside
#:   the dumbbell plot would put two pictures of one data set on one panel, at two
#:   epsilons, and the eps = 0 axis cannot be produced by the repository's own definition
#:   (see :func:`_assert_canonical_epsilon`).  The shipped list is four lines of numbers the
#:   plot and the caption already carry.
#: * The micrographs: rebuilt from the six lossless PNGs, which is what the guide asks for,
#:   and not from ``micrograph_grid.pdf``.  The guide's four cautions about that crop are
#:   all closed here: each row label has its own gutter, the bare ordinals are dropped and
#:   each row is named by construct, the control is named as the control, and the panel
#:   never implies all three shipped designs were imaged (C03 shipped and has no row).
#:
#: Role -> the author's own glyph for the object that role handed on.  Four roles, four
#: glyphs, and NONE of them is drawn here: round 18 still drew the orchestrator's balloon,
#: and the author's own art covers all four once the glyph is chosen for the handoff rather
#: than for the persona.
#:
#: * orchestrator -- ``celltype_blob_row``: four cell types with a dashed ring on the one
#:   that was asked for.  The orchestrator's output is the goal, and the goal is a cell
#:   type.  The author's ``user_prompt_icon`` is the literal request box and carries the
#:   author's own 4 pt body text, which sets at about 2 pt in a 37 mm card.
#: * biologist -- :data:`SEED_GLYPH`, two of the author's primitives set side by side:
#:   the extracted window slab and then the gene model under its transcription start
#:   arrow.  ROUND 23 ADDED THE SLAB, against a measured finding of the round-22 review:
#:   "the Biologist's gene cartoon does not mark the selected seed windows ... Readers
#:   cannot learn which regulatory interval was selected."  The gene model alone draws a
#:   locus and says nothing about what was cut out of it.  The pairing is the guide's own
#:   recipe, section 4: "Compose one row per gene as: ``upstream_window_bar.pdf`` to the
#:   left, then ``gene_model_tss.pdf`` to the right, with the gene model's own TSS arrow
#:   sitting at the boundary between them."  See :func:`draw_seed_glyph`.
#: * aiml -- ``ism_heatmap_with_key``: the 4 x 40 substitution grid with one cell boxed,
#:   AND the author's own diverging colour key under it, reading "lower" to "higher".
#:   ROUND 23 SWAPPED THE KEYLESS CROP FOR THIS ONE, against the same review: "the AI/ML
#:   heatmap has no value key ... Readers cannot learn what the heatmap colors mean."
#:   The author drew that key and the figure it came out of prints it directly under the
#:   map, so the fix costs this panel no type of its own and no invention: the two words
#:   are the author's, inside the author's art.  It replaces ``neural_net``, which an
#:   earlier review measured: "the neural-network filaments ... become fragile", and at
#:   6 mm tall the five layers are a grey smudge.  The oracle is still named, on the tag
#:   over the plot that draws its output.
#: * comp -- ``motif_scan_track``: the TF-motif slab as scanned, which is the object the
#:   card's own line is about.
#:
#: ``motif_scan_track`` was cut from inside the lavender Computational Biologist container
#: and carries that container's pale fill, so it prints on a near-white slab rather than on
#: the page.  The alternative, ``motif_scan_addsub_assembly``, is 138 pt tall and does not
#: fit a 26 mm card band.
ROLE_CARTOON = {"orchestrator": "celltype_blob_row", "biologist": None,
                "aiml": "ism_heatmap_with_key", "comp": "motif_scan_track"}
#: The biologist's card is two of the author's primitives, in the guide's own order: the
#: window that was cut, then the gene it was cut upstream of.  :func:`draw_seed_glyph`
#: places them at ONE scale factor, so the slab's size against the gene model is the
#: author's own and not a choice made here.
SEED_GLYPH = ("upstream_window_bar", "gene_model_tss")
#: The white between the two, as a fraction of the slab's own width.  The guide puts the
#: gene model's bent TSS arrow "at the boundary between them", so the gap is the arrow's
#: and nothing may stand in it.
SEED_GAP_FRAC = 0.04
#: The rule that marks the slab as the thing this role selected, as a fraction of the
#: slab's height, and the white between the slab and it.
#:
#: It is drawn, not the author's, and it is the one mark this panel adds to the strip.  A
#: plain grey slab beside a gene says "there is sequence upstream"; a reader cannot tell
#: it is the biologist's OUTPUT.  The rule takes ``AGENT_INK["biologist"]``, which is the
#: ink the role's own name takes on the line directly under it and the ink panel a gives
#: this role, so the mark reads as that role's and may not be read as a second encoding.
SEED_RULE_H, SEED_RULE_PAD = 0.22, 0.30
#: The author's own "feeds into" arrow, from the sequence-to-function cartoon.  The guide:
#: "A short solid black arrow means 'feeds into'."  Three of them join the four cards.
ARROW_CARTOON = "seq2func_arrow_right"
#: The wet-lab block the author asked to have back is :data:`WETLAB_CARTOON`, declared
#: beside the function that places it.
#: What a cartoon is rasterised at before it is drawn.  The clips are vector (except the
#: four blobs of ``celltype_blob_row``, which are rasters at 1913 ppi as placed), and
#: matplotlib cannot place a PDF page, so each one is rendered once per build and drawn
#: with ``imshow``.  :func:`load_cartoon` asserts the effective resolution at the size the
#: panel actually draws it, against :data:`CARTOON_PPI_FLOOR`, so a glyph that is enlarged
#: past its own ceiling fails the build instead of printing soft.
#:
#: It came up from 1200 in round 19.  ``gene_model_tss`` is 41 pt wide and the card it
#: fills is 37 mm, which is an enlargement of 2.5: at 1200 dpi the drawn glyph would stand
#: at 472 ppi, under the floor.
CARTOON_DPI = 2400
CARTOON_PPI_FLOOR = 600
#: WHAT THE PDF HOLDS, WHICH THE FLOOR ABOVE DID NOT MEASURE.  Until 2026-11-09 every glyph
#: was drawn with ``imshow(interpolation="lanczos")``, and for any interpolation but "none"
#: matplotlib resamples the array to ``savefig.dpi`` (300) before it writes the PDF.  The
#: floor was asserted on the array, so it passed at 1500 to 2900 ppi while the file held
#: 300: the blastula went in 138 px across from an 839 px source, and the author saw it
#: pixelated.  :func:`show_art` now sets the pixels the PDF will hold, once, and draws with
#: ``interpolation="none"``, which a vector backend embeds unsampled.
#: :func:`check_embedded` reads the written PDF back and finds every glyph at its own
#: pixel count, so the floor is now a measurement of the file.
#:
#: Vector clips are embedded at this resolution at their drawn size.  The BioRender
#: embryos keep their own pixels, which is more: see :func:`native_px`.
EMBED_PPI = 1200
#: Every glyph :func:`show_art` placed: (name, x in, y in from the top, w in, h in, px
#: wide, px high).
_EMBEDDED: list[tuple] = []
#: THE AUTHOR'S 2026-11-09 RULINGS, one switch each, so the earlier panel is one edit away.
#:
#: ``TAGS``: "remove all the headlines".  The four block tags -- designed, predicted
#: (DanioDecima, Zebrahub), built, imaged, 48-53 hpf -- leave the panel; the caption carries
#: the chain they named.  The facts behind them are still verified at build time.
TAGS = False
#: ``LEAN_KEY``: "keep only the bare minimum of the legends".  The key keeps one word or two
#: per mark and loses its count line; see :data:`KEY_WORDS`.
LEAN_KEY = True
#: ``AXIS_TB_ON``: the footnote "B: 24 background cell types" goes to the caption.
AXIS_TB_ON = False
#: ``MICRO_CAVEAT_ON`` and ``CONTROL_NOTE_ON``: the plate's caveat line and the control's
#: note go to the caption; the column heads become "merge" and "mNeonGreen".
MICRO_CAVEAT_ON = False
CONTROL_NOTE_ON = False
#: ``WET_NOTES_ON``: the shipped list keeps its three names; "3 shipped, unranked", "imaged,
#: not shown" and "F0 mosaics" go to the caption.
WET_NOTES_ON = False
#: ``AUTHOR_LABELS``: the names and the front label the author set by hand in the
#: Illustrator composite of 2026-11-07, measured off that PDF: see :data:`PLOT_LABEL`.
AUTHOR_LABELS = True
#: ``YOLK_RING_ON``: the author deleted the three dashed yolk rings in Illustrator.  The
#: yolk is still measured (:func:`measure_yolks`) and printed; it is no longer drawn.
YOLK_RING_ON = False
#: ``LIGHT_ONLY``: every string in the author's composite is Avenir Light, including the
#: role names and the imaged constructs, which the build set in the Roman cut.  The imaged
#: pair is marked by its pins and by tone, not by weight.
LIGHT_ONLY = True


def native_px(name, w_pt):
    """The pixel width of a raster glyph's own source across its page, or ``None``.

    Among the glyphs this panel places, the concept cartoon's BioRender embryos are the
    rasters whose own pixels set the print quality.  For those the PDF gets the source's
    own pixel count (839 across the blastula), so the author's art is neither downsampled
    nor upsampled past what exists.
    """
    import json
    g = json.load(open(CONCEPT_MANIFEST, encoding="utf-8"))["glyphs"].get(name)
    if not g or not g.get("raster"):
        return None
    return int(round(w_pt / 72.0 * max(r["x_ppi"] for r in g["raster"])))


def show_art(fig, ax, a, w_in, h_in, name, native=None):
    """Draw glyph array *a* into *ax* at the pixels the PDF will hold.  Returns its ppi.

    The array is resampled once, with Lanczos, to :data:`EMBED_PPI` at the drawn width or
    to *native* pixels if that is more, and never up.  ``interpolation="none"`` then makes
    the PDF and SVG backends embed exactly those pixels.
    """
    from PIL import Image
    want = min(a.shape[1], max(int(round(w_in * EMBED_PPI)), native or 0))
    if want < a.shape[1]:
        hh = max(1, int(round(a.shape[0] * want / a.shape[1])))
        u8 = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
        a = np.asarray(Image.fromarray(u8).resize((want, hh), Image.LANCZOS),
                       dtype=np.float64) / 255.0
    ax.imshow(a, aspect="auto", interpolation="none")
    W, H = fig.get_size_inches()
    p = ax.get_position()
    _EMBEDDED.append((name, p.x0 * W, (1.0 - p.y1) * H, p.width * W, p.height * H,
                      a.shape[1], a.shape[0]))
    return a.shape[1] / w_in


def check_embedded(pdf_path):
    """Find every glyph :func:`show_art` placed in the written PDF, at its own pixels.

    Returns ``[(name, px wide, px high, ppi as printed), ...]``.  A glyph the PDF holds at
    any other pixel count, or not at all where it was placed, fails the build.
    """
    import fitz
    page = fitz.open(pdf_path)[0]
    infos = page.get_image_info()
    out = []
    for name, x, y, w, h, pw, ph in _EMBEDDED:
        hit = [i for i in infos if i["width"] == pw and i["height"] == ph
               and abs(i["bbox"][0] - x * 72.0) < 0.6 and abs(i["bbox"][1] - y * 72.0) < 0.6
               and abs((i["bbox"][2] - i["bbox"][0]) - w * 72.0) < 0.6]
        assert hit, (
            f"{name}: the PDF holds no {pw} x {ph} px image at ({x * 72:.1f}, {y * 72:.1f}) "
            "pt; the art was resampled on its way into the file")
        ppi = pw / w
        assert ppi >= CARTOON_PPI_FLOOR, (
            f"{name} prints at {ppi:.0f} ppi, under the {CARTOON_PPI_FLOOR} ppi floor")
        out.append((name, pw, ph, ppi))
    return out

_CARTOON_CACHE: dict[str, tuple] = {}

# THE AUTHOR'S ZOOM WEDGES, AND WHY TWO GLYPHS ARRIVE WITH HALF OF ONE ATTACHED.
#
# ``CARTOON_GUIDE.md``: "A grey dashed wedge means 'zoom in on this span'.  Two of them
# exist in the original.  One opens the grey upstream block into the TF-motif slab.  The
# other opens the red block into the ISM heatmap.  A wedge is not a process step.  It is
# a magnification."
#
# In the author's own figure each wedge has two ends: a span on an element above, and the
# enlargement below.  The glyph cut from the page keeps the enlargement and the bottom
# tip of the wedge, and the span it came from is in a different glyph.  So in THIS panel
# the two dashed stubs open out of nothing, which is what the round-25 review saw:
# "remove unexplained dashed corner marks".
#
# They are removed by cropping, not by redrawing: :func:`drop_wedge` finds the first row
# of the glyph's own body and keeps the body.  Nothing inside the art is altered, and the
# crop is refused if the band above the body holds any ink darker than
# :data:`WEDGE_PALE`, which is what makes it a crop of a dashed hairline and not a crop
# of the picture.
WEDGE_GLYPHS = ("ism_heatmap_with_key", "motif_scan_track")
#: A row belongs to the body when this share of it is not paper.  A dashed diagonal
#: covers about 2 per cent of a row; the heatmap's frame and the motif slab's top edge
#: each cover over 90.
WEDGE_BODY_COVER = 0.5
#: The darkest ink the discarded band may hold.  The wedges print at grey 0.59 and 0.64;
#: anything darker than this is part of the picture and the crop is refused.
WEDGE_PALE = 0.5
#: The most of a glyph's edge a wedge may account for.  Measured: 8.9 per cent of the
#: heatmap's height, 10.5 of the motif track's, and 1.5 and 3.5 per cent of their widths.
WEDGE_MAX = 0.25
#: The blank gutter, as a share of the glyph's width, that has to stand between the body
#: and a detached mark before that mark is read as a leftover of the cut rather than as
#: part of the picture.  Measured on the heatmap: 12 blank columns, 1.3 per cent.
WEDGE_GUTTER = 0.01
#: The most of the discarded right-hand band that may be ink.  Measured: 0.28 per cent
#: of the heatmap's band, which is an eleven-pixel tick at 600 dpi.
WEDGE_TAIL_INK = 0.005
#: What each crop actually removed, filled in by :func:`drop_wedge` and printed by
#: :func:`main`, so the claim "the wedge is gone" is a measurement in the build log.
WEDGE_CUTS: list[tuple] = []


def drop_wedge(name, a, w_pt, h_pt):
    """Crop the author's dangling zoom wedge off *a*, and prove what went.

    Two bands go: the rows above the glyph's own body, which hold the dashed diagonal,
    and the columns beyond its right edge, which hold the blank run and the detached tick
    the wedge left behind.  Returns ``(cropped array, page width pt, page height pt)``,
    both dimensions scaled by what was removed, so :func:`draw_cartoon` fits what is left
    by the same rule as any other glyph and the art is never stretched.

    Every discarded pixel is tested before it goes.  The top band must be pale, because a
    dashed hairline is pale and the picture is not.  The right band must be blank, or its
    ink must stand beyond a blank gutter and amount to almost nothing, because a mark cut
    off from the body by white is a leftover of the cut.
    """
    lum = a.mean(axis=2)
    cover = (lum < 0.95).mean(axis=1)
    body = int(np.argmax(cover >= WEDGE_BODY_COVER))
    assert cover[body] >= WEDGE_BODY_COVER, (
        f"{name} has no row that reads as a body: the fullest is {cover.max():.3f}")
    assert 0 < body <= WEDGE_MAX * len(cover), (
        f"{name}: the band above its body is {body} of {len(cover)} rows, which is "
        f"{body / len(cover):.1%} of the glyph and not a hairline")
    cut = lum[:body]
    assert cut.min() > WEDGE_PALE, (
        f"{name}: the band this would discard holds ink at {cut.min():.2f}, darker than "
        f"the {WEDGE_PALE} a dashed wedge prints at.  That is picture, not a wedge")
    assert (cut < 0.95).mean() < 0.1, (
        f"{name}: the band this would discard is {(cut < 0.95).mean():.1%} covered; a "
        "dashed diagonal covers a few per cent of it")
    a, lum = a[body:], lum[body:]

    ccov = (lum < 0.95).mean(axis=0)
    right = int(np.max(np.nonzero(ccov >= WEDGE_BODY_COVER)[0]))
    tail = ccov[right + 1:]
    assert len(tail) <= WEDGE_MAX * len(ccov), (
        f"{name}: {len(tail)} of {len(ccov)} columns stand past its body, which is "
        f"{len(tail) / len(ccov):.1%} of the glyph and not a wedge's tail")
    ink = np.nonzero(tail > 0)[0]
    if ink.size:
        gutter = int(ink[0])
        assert gutter >= WEDGE_GUTTER * len(ccov), (
            f"{name}: the mark past its body stands {gutter} columns clear, under the "
            f"{WEDGE_GUTTER:.0%} gutter that makes it a leftover of the cut")
        share = float((lum[:, right + 1:] < 0.95).mean())
        assert share <= WEDGE_TAIL_INK, (
            f"{name}: the band this would discard is {share:.2%} ink, over the "
            f"{WEDGE_TAIL_INK:.1%} a cut leaves behind.  That is picture")
    keep = a[:, :right + 1]
    WEDGE_CUTS.append((name, body, body + a.shape[0], float(cut.min()),
                       a.shape[1] - (right + 1), a.shape[1],
                       float((lum[:, right + 1:] < 0.95).mean()) if ink.size else 0.0))
    return keep, w_pt * (right + 1) / a.shape[1], h_pt * (1.0 - body / (body + a.shape[0]))


#: ONE REPORTER, ONE COLOUR, AND THE AUTHOR AUTHORISED CHANGING THEIR OWN ART TO GET IT.
#:
#: The reporter was drawn three ways across 40 mm of page: red in the construct, blue in
#: the embryo cartoons, green in the photographs.  The review put it plainly -- "the
#: reporter changes from red in the construct to blue in the embryo cartoons to green in
#: the microscopy, making one experiment look like several different reporters or
#: channels" -- and the author ruled on 2026-10-27 for "green everywhere it is drawn",
#: over leaving it, over fixing only the blue, and over greying the embryos.
#:
#: This is a departure from the rule every other glyph on this panel is held to, that
#: reused art keeps the author's colours.  :func:`main` records the two recoloured pieces
#: as MODIFIED reused art, naming the source, the colour before, the colour after and the
#: authorisation, and asserts that the record names exactly the pieces the build changed.
#:
#: WHICH GREEN, AND IT IS NOT TYPED.  Its HUE is measured off the microscope on every
#: build: the bright puncta of the three mNeonGreen tiles sit at 120.1, 120.1 and 120.2
#: degrees, because the camera recorded a pure green channel, and the drawn reporter takes
#: the mean of those three.  So the cartoons are coloured by the data rather than by a
#: choice, and if the plate is ever re-extracted the drawn colour follows it.
#:
#: WHAT IS DECLARED HERE IS ONLY HOW BRIGHT AND HOW SATURATED, and both are print
#: decisions rather than measurements.  They are set so that the result stands clear of
#: ``AGENT["biologist"]``, which is the one green ``agstyle`` holds and which names a role
#: ON THIS PANEL: 43.7 degrees of hue and 28 grey levels at these values.  A green that
#: traded the AI/ML Scientist's blue for the Biologist's green would have moved the
#: collision rather than closed it.  :func:`verify_reporter_green` measures all three
#: numbers on every build and fails on any of them.
#:
#: ``verify_figures.py`` warns on a literal hex in a panel, and rightly: every colour on
#: this figure comes from ``agstyle``.  There is no second green there to take -- the
#: palette's only one is the Biologist's own -- so this colour is derived instead of
#: typed, which is the honest form of the exception and leaves the check clean.
REPORTER_SV = (0.75, 192 / 255)
#: Set by :func:`verify_reporter_green` before anything is drawn.  It is ``None`` until
#: then, and :func:`recolour_reporter` refuses to run without it, so no glyph can be
#: recoloured to a colour the microscope has not been read for.
REPORTER_GREEN = None
#: Which glyphs are recoloured, and the hue window of the reporter in each.  The window
#: for the construct wraps zero, because its block is red.
#:
#: NOTHING BUT HUE MOVES.  Each selected pixel keeps its own saturation and its own value,
#: so the stripe keeps the light-to-dark gradient the author drew, the antialiased edges
#: stay soft, and a pixel with no colour in it cannot be selected at all.  That is what
#: keeps the yolk's yellow, the body's tan and the white surround out of it: they are
#: outside the window, and :func:`recolour_reporter` counts them before and after.
RECOLOUR = {"wetlab_reporter_construct": ((330.0, 20.0), (0.080, 0.300)),
            "embryo_stage_1": ((170.0, 265.0), (0.005, 0.120)),
            "embryo_stage_6": ((170.0, 265.0), (0.040, 0.300))}
#: The least colour a pixel must carry to be recoloured at all.  Stage 6's stripe is a
#: pale blue at a mean saturation of 0.18, so this is low by necessity and measured: a
#: floor of 0.25 selected 0.03 per cent of that glyph and left the stripe blue.
RECOLOUR_SAT_FLOOR = 0.06
RECOLOUR_VAL_FLOOR = 0.10
#: What the build measured when the recolour was written, kept so a later re-cut that
#: changes the art is visible as a change in these shares rather than passing silently.
RECOLOUR_SEEN = {}


def _hsv(a):
    """Hue in degrees, saturation and value for an RGB array in [0, 1]."""
    mx, mn = a.max(2), a.min(2)
    d = mx - mn
    sat = np.where(mx > 1e-9, d / np.maximum(mx, 1e-9), 0.0)
    h = np.zeros_like(mx)
    nz = d > 1e-9
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    ri = (mx == r) & nz
    gi = (mx == g) & nz & ~ri
    bi = (mx == b) & nz & ~ri & ~gi
    with np.errstate(invalid="ignore", divide="ignore"):
        h[ri] = (60.0 * ((g - b) / d)[ri]) % 360.0
        h[gi] = (60.0 * (2.0 + ((b - r) / d))[gi]) % 360.0
        h[bi] = (60.0 * (4.0 + ((r - g) / d))[bi]) % 360.0
    return h, sat, mx


def recolour_reporter(name, a):
    """Move the reporter's hue to green in one of the author's glyphs, and prove the rest.

    Returns the recoloured array.  Six things are measured here and every one can fail,
    because a hue map over a raster is exactly the operation that quietly takes the yolk
    with it:

    1. the share of pixels changed is inside the band declared for this glyph;
    2. no pixel is left in the source hue window, so the map was complete;
    3. the yolk's yellow is untouched, counted before and against after;
    4. the body's tan is untouched, the same way;
    5. the white surround is untouched, so the soft mask is intact;
    6. the corner pixel is still paper, so no tinted box went behind the art.
    """
    import colorsys
    assert REPORTER_GREEN is not None, (
        "the reporter's green is measured off the micrographs and verify_reporter_green "
        "has not run yet; nothing may be recoloured before it does")
    (lo, hi), band = RECOLOUR[name]
    h, sat, val = _hsv(a)
    wrap = lo > hi
    inwin = ((h >= lo) | (h <= hi)) if wrap else ((h >= lo) & (h <= hi))
    sel = inwin & (sat >= RECOLOUR_SAT_FLOOR) & (val >= RECOLOUR_VAL_FLOOR)
    def _count(h0, h1):
        return int((((h >= h0) & (h <= h1)) & (sat >= RECOLOUR_SAT_FLOOR)).sum())
    before = (_count(45.0, 70.0), _count(20.0, 45.0), int((a.min(2) >= 0.97).sum()))
    target = colorsys.rgb_to_hsv(*matplotlib.colors.to_rgb(REPORTER_GREEN))[0] * 360.0
    out = a.copy()
    idx = np.argwhere(sel)
    for y, x in idx:
        _, s_px, v_px = colorsys.rgb_to_hsv(*a[y, x])
        out[y, x] = colorsys.hsv_to_rgb(target / 360.0, s_px, v_px)
    share = sel.sum() / sel.size
    assert band[0] <= share <= band[1], (
        f"{name}: the recolour changed {share:.2%} of its pixels, outside the "
        f"{band[0]:.1%} to {band[1]:.1%} this glyph was measured at.  A hue map that "
        "runs away takes the yolk with it")
    h2, sat2, val2 = _hsv(out)
    left = (((h2 >= lo) | (h2 <= hi)) if wrap else ((h2 >= lo) & (h2 <= hi)))
    left = left & (sat2 >= RECOLOUR_SAT_FLOOR) & (val2 >= RECOLOUR_VAL_FLOOR)
    assert not left.any(), (
        f"{name}: {left.sum()} pixels are still the reporter's old colour")
    h, sat, val = h2, sat2, val2
    after = (_count(45.0, 70.0), _count(20.0, 45.0), int((out.min(2) >= 0.97).sum()))
    assert before == after, (
        f"{name}: the recolour moved something it was not aimed at.  yolk yellow, body "
        f"tan and paper went {before} -> {after}")
    assert float(out[0, 0].min()) >= 0.97, (
        f"{name}: the corner is {out[0, 0].round(3)} and not paper; the recolour put a "
        "box behind the author's art")
    RECOLOUR_SEEN[name] = (share, before[0] / sel.size, before[1] / sel.size)
    return out


def verify_reporter_green(frames):
    """Check the drawn reporter green against the microscope's own, and against the roles.

    The first of the three is the one that makes the choice a measurement: the bright
    puncta of each mNeonGreen tile are read for their hue, and the colour the cartoons
    are recoloured to has to be that hue.  The other two are the collisions a green could
    walk into on this page.
    """
    import colorsys
    global REPORTER_GREEN
    seen = []
    for did, _, sig in GRID_ROWS:
        g = frames[sig][0]
        cut = max(0.25, float(np.percentile(g[..., 1], 99.8)))
        bright = g[g[..., 1] > cut]
        assert len(bright) >= 50, (sig, len(bright))
        h, _, _ = _hsv(bright.reshape(1, -1, 3))
        seen.append(float(h.mean()))
    # The three tiles have to agree about the hue before it is worth taking a mean of:
    # they are three acquisitions on two rigs and a disagreement would mean the green a
    # reader sees is not one colour in the data either.
    assert max(seen) - min(seen) <= 2.0, (
        f"the three mNeonGreen tiles disagree about their own hue: "
        f"{[round(v, 1) for v in seen]}")
    got = float(np.mean(seen))
    REPORTER_GREEN = matplotlib.colors.to_hex(
        colorsys.hsv_to_rgb(got / 360.0, REPORTER_SV[0], REPORTER_SV[1]))
    bio = AGENT["biologist"]
    bh = colorsys.rgb_to_hsv(*matplotlib.colors.to_rgb(bio))[0] * 360.0
    dh = min(abs(got - bh), 360.0 - abs(got - bh))
    dg = abs(_grey8(REPORTER_GREEN) - _grey8(bio))
    assert dh >= 35.0, (
        f"the reporter green stands {dh:.1f} degrees of hue off {bio}, which is the "
        "Biologist's own ink on this panel; the collision moved rather than closed")
    assert dg >= 18, (
        f"the reporter green prints as grey {_grey8(REPORTER_GREEN)} against {_grey8(bio)} "
        "for the Biologist; on a greyscale press the two would be one colour")
    return (got, seen, dh, dg)


def load_cartoon(name):
    """Return (RGB array, page width pt, page height pt) for one of the author's glyphs.

    Three things are checked before the pixels exist, on the same discipline the
    micrographs are held to: the file's SHA-256 against ``cartoons/manifest.json``, its
    byte count, and the rendered page box against the page size the manifest records.  A
    re-cut or re-exported glyph therefore fails the build rather than printing something
    the panel's own notes no longer describe.
    """
    import hashlib
    import json
    if name in _CARTOON_CACHE:
        return _CARTOON_CACHE[name]
    import fitz
    # WHICH OF THE AUTHOR'S TWO FILES THIS GLYPH CAME OUT OF.  Each manifest names its own
    # source PDF and that name is asserted, so a glyph cut from somewhere else cannot
    # arrive by being listed in either: see :data:`CARTOON_SOURCES`.
    hit = []
    for mpath, want in CARTOON_SOURCES.items():
        m = json.load(open(mpath, encoding="utf-8"))
        assert os.path.basename(m["source_pdf"]) == want, (mpath, m["source_pdf"])
        if name in m["glyphs"]:
            # The root this glyph was cut from, verified by content the same way the
            # micrographs' is: see :func:`source_pdf`.
            source_pdf(m, f"the manifest holding {name!r}")
            hit.append((mpath, m))
    assert len(hit) == 1, (
        f"{name} is in {len(hit)} of the author's manifests; it has to be in exactly one")
    man = hit[0][1]
    g = man["glyphs"][name]
    path = os.path.join(CARTOON_DIR, g["pdf"])
    raw = open(path, "rb").read()
    got = hashlib.sha256(raw).hexdigest()
    assert got == g["sha256"], (
        f"{name} is not the glyph the manifest describes: sha256 {got[:16]} against "
        f"{g['sha256'][:16]}.  This is the author's own art and the panel will not draw a "
        "clip it cannot prove is the one that was cut")
    assert len(raw) == g["bytes"], (name, len(raw), g["bytes"])
    doc = fitz.open(path)
    page = doc[0]
    w_pt, h_pt = page.rect.width, page.rect.height
    assert abs(w_pt - g["page_pt"]["w"]) < 0.02 and abs(h_pt - g["page_pt"]["h"]) < 0.02, (
        name, (w_pt, h_pt), g["page_pt"])
    pm = page.get_pixmap(dpi=CARTOON_DPI, alpha=False)
    a = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, pm.n)
    a = a[..., :3].astype(np.float64) / 255.0
    doc.close()
    if name in WEDGE_GLYPHS:
        a, w_pt, h_pt = drop_wedge(name, a, w_pt, h_pt)
    if name in RECOLOUR:
        # The author's own art, with the author's authorisation, and nothing but hue
        # moved: see :data:`REPORTER_GREEN` and :func:`recolour_reporter`.
        a = recolour_reporter(name, a)
    _CARTOON_CACHE[name] = (a, w_pt, h_pt)
    return _CARTOON_CACHE[name]


def draw_cartoon(fig, name, x_in, y_in, box_w, box_h, align="left"):
    """Draw one of the author's glyphs as large as it fits in a box, and report its size.

    Every cartoon in the panel is fitted to a box by the same rule -- scale until one of
    the two dimensions touches -- and the boxes of one group are equal, so a reader cannot
    read a size difference between two glyphs as a difference in the thing they stand for.
    The glyphs' own aspects differ by a factor of ten, which is a property of the author's
    art and not of this panel's data.

    Returns ``(drawn width, drawn height, effective ppi)`` in inches and dots per inch.
    """
    a, w_pt, h_pt = load_cartoon(name)
    s = min(box_w / (w_pt / 72.0), box_h / (h_pt / 72.0))
    w_in, h_in = w_pt / 72.0 * s, h_pt / 72.0 * s
    x = x_in if align == "left" else x_in + (box_w - w_in) / 2
    ax = ax_at(fig, x, y_in + (box_h - h_in) / 2, w_in, h_in)
    ppi = show_art(fig, ax, a, w_in, h_in, name, native_px(name, w_pt))
    ax.set_zorder(2)
    assert ppi >= CARTOON_PPI_FLOOR, (
        f"{name} is drawn {w_in * 25.4:.1f} mm wide at {ppi:.0f} ppi, under the "
        f"{CARTOON_PPI_FLOOR} ppi floor")
    return w_in, h_in, ppi


def draw_seed_glyph(fig, x_in, y_in, box_w, box_h):
    """The window the biologist cut, beside the gene it was cut upstream of.

    Two of the author's own primitives at ONE scale factor, bottom-aligned on the shared
    genomic line, with the gene model's bent TSS arrow standing in the gap between them,
    which is the arrangement ``CARTOON_GUIDE.md`` section 4 prescribes.  Under the slab is
    the one rule this panel draws into the run strip, in the biologist's own agent ink: it
    is what turns "there is sequence upstream of a gene" into "this interval is what the
    role selected", which is the round-22 review's finding about this card.

    Returns ``[(name, drawn width mm, drawn height mm, ppi), ...]`` for both pieces.
    """
    (wa, wpw, wph), (ga, gpw, gph) = (load_cartoon(n) for n in SEED_GLYPH)
    gap_pt = SEED_GAP_FRAC * wpw
    span_pt, tall_pt = wpw + gap_pt + gpw, max(wph, gph)
    # One factor for both, so the slab's size against the gene is the author's own.  The
    # rule and its white are part of what has to fit, so they are in the height here.
    s = min(box_w / (span_pt / 72.0),
            box_h / ((tall_pt * (1.0 + SEED_RULE_PAD + SEED_RULE_H)) / 72.0))
    out = []
    y_bot = y_in + (box_h - tall_pt * (1.0 + SEED_RULE_PAD + SEED_RULE_H) * s / 72.0) / 2.0
    for name, (a, pw, ph), left_pt in ((SEED_GLYPH[0], (wa, wpw, wph), 0.0),
                                       (SEED_GLYPH[1], (ga, gpw, gph), wpw + gap_pt)):
        w_in, h_in = pw / 72.0 * s, ph / 72.0 * s
        # Bottom-aligned: both primitives are drawn sitting on the locus's own line.
        ax = ax_at(fig, x_in + left_pt / 72.0 * s,
                   y_bot + (tall_pt / 72.0 * s - h_in), w_in, h_in)
        ppi = show_art(fig, ax, a, w_in, h_in, name)
        ax.set_zorder(2)
        assert ppi >= CARTOON_PPI_FLOOR, (
            f"{name} is drawn {w_in * 25.4:.1f} mm wide at {ppi:.0f} ppi, under the "
            f"{CARTOON_PPI_FLOOR} ppi floor")
        out.append((name, w_in * 25.4, h_in * 25.4, ppi))
    slab_w = wpw / 72.0 * s
    rule_y = y_bot + tall_pt / 72.0 * s * (1.0 + SEED_RULE_PAD)
    rb = block(fig, x_in, rule_y, slab_w, tall_pt / 72.0 * s * SEED_RULE_H, z=3)
    rb.add_patch(matplotlib.patches.Rectangle(
        (0.0, 0.0), 1.0, 1.0, transform=rb.transAxes, clip_on=False,
        facecolor=AGENT_INK["biologist"], edgecolor="none"))
    # The mark may not be read as a third glyph: it is as wide as the slab it underlines
    # and no wider, which is the whole of its statement.
    assert abs(slab_w - wpw / 72.0 * s) < 1e-9
    return out, slab_w, span_pt / 72.0 * s


# ------------------------------------------------------------------- the role icons
#: Role -> the author's own card for that role, in the old panel b.  The icon this panel
#: draws is cut out of that card at build time.
#:
#: The author, 2026-10-24: "make it explicit on how each subagent is doing - like
#: Biologist (icon), AI/ML Scientist, and Comp Biologist, as well as the orchestrator
#: agent."  The old panel b draws four faces and they are the figure's strongest piece of
#: visual identity: ``CARTOON_GUIDE.md`` section 7, "Four face icons, all distinct.  The
#: Orchestrator has a circle head with two antenna stubs.  The Biologist Agent has a plain
#: round head on a body.  The AI Research Scientist Agent has a hair tuft.  The Comp
#: Biologist Agent wears goggles."
#:
#: The staged files are whole cards, 112 to 326 pt wide carrying five to eight lines of
#: the author's own 4 pt body text; placed whole in a 38 mm card that text sets at about
#: 2 pt.  What is reused is the face, which is why :func:`role_icon` measures the icon out
#: of the card rather than placing the card.  The crop is a rectangle of the author's own
#: render, so the art is still the author's and nothing is redrawn.
ROLE_CARD = {"orchestrator": "orchestrator_header", "biologist": "subagent_biologist",
             "aiml": "subagent_aiml", "comp": "subagent_compbio"}
#: How far down the card the icon is looked for, in points from the card's first ink.  It
#: bounds the search and nothing else: the icon's own box is then measured inside it, and
#: :func:`role_icon` fails unless the ink it found is followed by white *within* the band,
#: which is what proves the band ended on the icon and not part-way through the card.
ICON_BAND_PT = 15.0
#: How deep the face's own rows are searched for, in points from the card's first ink.  It
#: is deeper than :data:`ICON_BAND_PT` because the tallest face is 14.6 pt and the white
#: under it has to fall inside the band; it may not be as deep as the column search,
#: because by 22 pt the card's body text has closed the gutter beside the face.
ICON_DEPTH_PT = 22.0
#: The white a column run has to be followed by before the icon is taken to have ended, in
#: points.  It is the gutter between the author's face and the title beside it.
ICON_GAP_PT = 3.0
#: The white under the face, in points, before the card's first body line.
ICON_BLANK_PT = 1.2
#: What counts as ink in the author's line art: anything under this relative luminance.
#: The three sub-agent cards carry the container's cream fill ``#fffbeb`` behind them,
#: which sits at 0.98, and the author's strokes are near-black.  The floor is nowhere near
#: either, and :func:`role_icon` asserts the measured box rather than trusting it.
ICON_INK = 0.62
#: The box every measured face has to fall in, in points.  It is a check and not a
#: setting: the three sub-agent faces measure 9.7 x 14.0 pt each and the orchestrator's
#: 10.8 x 12.1 pt, so a crop that caught a bullet line or lost the body would leave it.
#: The orchestrator's head is wider than the others, because of its two antenna stubs,
#: and its body is shorter, because the header strip it is cut from is only 55 pt tall.
ICON_BOX_PT = ((8.5, 11.0), (12.0, 16.0))

_ICON_CACHE: dict[str, np.ndarray] = {}


def role_icon(key):
    """Cut the author's own face for *key* out of the author's own card, and return it.

    The face sits at the card's top left with the role's title beside it and the card's
    body under it.  Both separations are white, so both are measurable.  Two bands do the
    work, and they are different depths because the two separations are:

    * The face's **columns** are the first run of inked columns in a band
      :data:`ICON_BAND_PT` deep, with the run ending at a :data:`ICON_GAP_PT` gutter.  The
      band has to be shallow: the gutter between the face and the title closes once the
      card's body text starts, and at 22 pt the run on two of the four cards widens from
      10 pt to 71 pt, which is the face plus the whole title.
    * The face's **rows** are then the first unbroken run of ink inside those columns,
      searched :data:`ICON_DEPTH_PT` deep.  It has to be deeper than the column band,
      because the biologist's face is 14.6 pt tall and the white under it has to be found.

    The bands bound the search; the box is the measurement, and :data:`ICON_BOX_PT` is
    what refuses a crop that caught a bullet line or lost the body.  Nothing here is a crop
    box typed off a render.

    Returns ``(RGBA array, width pt, height pt)``.  Alpha is the ink, so
    :func:`draw_role_icon` can key the face to the role's own colour and the cream card
    fill behind the three sub-agent cards does not come with it.
    """
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    a, w_pt, h_pt = load_cartoon(ROLE_CARD[key])
    px_per_pt = a.shape[0] / h_pt
    lum = a @ np.array([0.2126, 0.7152, 0.0722])
    ink = lum < ICON_INK
    rows = np.flatnonzero(ink.any(1))
    assert len(rows), f"{ROLE_CARD[key]} rendered blank"
    r0 = int(rows[0])
    band = ink[r0:r0 + int(round(ICON_BAND_PT * px_per_pt))]
    cols = band.any(0)
    idx = np.flatnonzero(cols)
    assert len(idx), f"no ink in the top {ICON_BAND_PT} pt of {ROLE_CARD[key]}"
    x0 = int(idx[0])
    gap_px, x, run = int(round(ICON_GAP_PT * px_per_pt)), int(idx[0]), 0
    while x < ink.shape[1] - 1 and run <= gap_px:
        x += 1
        run = 0 if cols[x] else run + 1
    x1 = x - run
    assert run > gap_px, (
        f"{ROLE_CARD[key]}: no {ICON_GAP_PT} pt gutter right of the face; the crop would "
        "take the role's title with it")
    # The face's own top and bottom, inside its own columns.  The top is not r0 on every
    # card: the Comp Biologist's crop opens on its container's own top border, 1.6 pt
    # above the face, so the scan starts at the first ink INSIDE the face's columns.
    strip = ink[r0:r0 + int(round(ICON_DEPTH_PT * px_per_pt)), x0:x1 + 1].any(1)
    inked = np.flatnonzero(strip)
    assert len(inked), f"{ROLE_CARD[key]}: the face's own columns hold no ink"
    top = int(inked[0])
    blank_px, y, run = int(round(ICON_BLANK_PT * px_per_pt)), top, 0
    while y < len(strip) - 1 and run <= blank_px:
        y += 1
        run = 0 if strip[y] else run + 1
    assert run > blank_px, (
        f"{ROLE_CARD[key]}: the face still has ink at the foot of a {ICON_DEPTH_PT} pt "
        "band, so the band ended inside the card and not under the face")
    r0, r1 = r0 + top, r0 + y - run
    w, h = (x1 - x0 + 1) / px_per_pt, (r1 - r0 + 1) / px_per_pt
    (w_lo, h_lo), (w_hi, h_hi) = ICON_BOX_PT
    assert w_lo <= w <= w_hi and h_lo <= h <= h_hi, (
        f"{key}'s face measures {w:.1f} x {h:.1f} pt, outside {ICON_BOX_PT}")
    patch = a[r0:r1 + 1, x0:x1 + 1]
    alpha = np.clip((ICON_INK - patch @ np.array([0.2126, 0.7152, 0.0722]))
                    / ICON_INK, 0.0, 1.0)
    out = np.dstack([np.ones_like(alpha), np.ones_like(alpha), np.ones_like(alpha), alpha])
    _ICON_CACHE[key] = (out, w, h)
    return _ICON_CACHE[key]


def draw_role_icon(fig, key, x_in, y_in, h_in):
    """Draw the author's face for *key*, keyed to that role's own ink.  Returns its width.

    The face is the author's art and the colour is this figure's.  ``CARTOON_GUIDE.md``
    records the four faces as black line work on the card's cream fill; keyed to
    :data:`agstyle.AGENT_INK` they carry the same mapping panel a and panel b set, which is
    what the author asked for: one colour per sub-agent, carried down the figure.
    """
    a, w_pt, h_pt = role_icon(key)
    w_in = h_in * w_pt / h_pt
    rgb = np.array(matplotlib.colors.to_rgb(AGENT_INK[key]))
    art = np.dstack([np.ones(a.shape[:2]) * rgb[i] for i in range(3)] + [a[..., 3]])
    ax = ax_at(fig, x_in, y_in, w_in, h_in)
    ppi = show_art(fig, ax, art, w_in, h_in, f"face:{key}")
    ax.set_zorder(4)
    assert ppi >= CARTOON_PPI_FLOOR, (
        f"{key}'s face is drawn {w_in * 25.4:.1f} mm wide at {ppi:.0f} ppi")
    return w_in, ppi


# ---------------------------------------------------------------------- the run strip
#: The strip is a full-width chain of four handoffs across the top of the panel.
#:
#: Where it has been.  Rounds 4 to 17 ran it as a column beside the plot and the image
#: grid, which held every tile to 25 x 13 mm.  Round 18 stacked it over the plot, which
#: took the tiles to 44 x 23 mm and left the strip a 66 mm column carrying four turn counts
#: and four small pictograms.  The round-18 review measured both halves of what was left:
#: the cards explained nothing about the design process, and "the upper-left roughly
#: one-fifth of the panel delivers four short role summaries, with substantial whitespace
#: and detached cartoons".
#:
#: It is now the author's own arrangement.  ``CARTOON_GUIDE.md``: "Above them sits the run
#: strip... Three solid black arrows join card 1 to card 2 to card 3 to card 4.  They mean
#: 'then', in wall-clock order."  Four cards across 170 mm give each glyph a 37 mm box
#: instead of a 21 mm one, give each card line 37 mm of measure at :data:`READ` instead of
#: 29 mm at 6 pt, and put the chain where a reader starts rather than in a corner.
#:
#: What it costs is 19 mm of panel height, and :func:`main` prints the arithmetic.
#: ROUND 23 TOOK IT FROM 0.360.  Two of the four glyphs grew a part: the AI/ML card now
#: carries the author's own colour key under the substitution map, and the biologist's
#: carries the window slab beside the gene model with the role's rule under it.  Both fit
#: a box by height, so at 0.360 the heatmap drew 27 mm wide in a 38 mm card and read as a
#: thumbnail.  The 1.5 mm of panel height this costs is what the two parts are worth.
#:
#: ROUND 25 TAKES IT TO 0.500, AND THE HEAT MAP IS THE WHOLE REASON.  The round-24
#: review: "the heatmap nucleotide labels approach 5 pt ... Simplify the heatmap
#: sufficiently that its intended operation remains visible after reduction."  The map is
#: the author's own art, so it may not be stretched or re-set; what this panel controls
#: is the box.  At 0.420 the glyph was HEIGHT-bound and drew 32.1 mm wide in a 38.1 mm
#: card, which is 6 mm of card width left unused and the author's A, C, G and T set at
#: about five points.  0.500 is the height at which the map becomes width-bound, so it
#: fills the card and its type comes up by 19 per cent, to about six points.  The other
#: three glyphs are already width-bound and do not change size; :func:`draw_cartoon`
#: centres each in its box, so what they gain is air.  The panel pays 2 mm of height.
CARD_GLYPH_H = 0.500
#: Air between a card's glyph and the first of its two lines.
CARD_AIR = 0.048
#: One :data:`READ` line, inches.  :data:`LINE_H` is the same length under the name the
#: plot uses for it.
CARD_LINE = LINE_H = 0.108
#: The band an arrow stands in, between two cards.
CARD_GAP = 0.185
#: How wide the author's arrow is drawn in that band.
ARROW_W = 0.105
#: The drawn height of a role's face, and the white between it and the role's name.
#:
#: One and a half :data:`READ` lines.  The author's faces measure 9.7 to 10.6 pt wide by
#: 12.0 to 14.0 pt tall, so at 11.7 pt tall they are drawn at about nine tenths of the
#: size the author set them and the goggles, the hair tuft and the antenna stubs that tell
#: the four apart are at the size the author drew them to be read at.  Both of a card's
#: lines are indented past the face, so the four faces stand in a column of their own.
ICON_H = 1.5 * CARD_LINE
ICON_PAD = 0.035
#: How far the face rises above the role line it stands on, so that a glyph half a line
#: taller than its type is centred on the pair of lines rather than hung from the first.
ICON_RISE = 0.026
#: The deepest card, in :data:`CARD_LINE` units: the role line, then the handoff, which
#: runs to two lines on the comp biologist's card.  See :data:`RUN`.
CARD_LINES = 3
#: The strip is a sum of what stands in it.
STRIP_H = CARD_GLYPH_H + CARD_AIR + CARD_LINES * CARD_LINE


#: THE AI/ML CARD'S KEY GOES ON TOP, AND ITS HEATMAP ON THE ARROWS' LINE.  The author,
#: 2026-11-09: "add the legend for the center heatmap at the top of the heatmap, and align
#: the heatmap at the center of the arrows horizontally".  ``ism_heatmap_with_key`` is one
#: glyph with the key under the grid, and :func:`draw_cartoon` centres the whole glyph in
#: its box, so the grid stood about 2 mm above the line the arrows and the other three
#: cards share.  The glyph is now cut once, at the widest white band between grid and key,
#: and both parts are drawn at the glyph's own scale: the grid centred on the arrows' line,
#: the key above it with the same white the author left between them.
HEAT_KEY_ON_TOP = True
#: A pixel row of the glyph is ink when any pixel in it is darker than this luminance.
HEAT_SPLIT_INK = 0.93
#: Where each part was drawn, filled in by :func:`draw_heatmap_card` for :func:`main`.
HEAT_PLACED: dict[str, tuple] = {}


def split_heatmap(a):
    """Cut the author's heatmap glyph into (grid rows, white rows between, key rows).

    The cut is the widest run of white rows with ink above and below it.  The grid's frame
    puts ink in every one of its own rows, so the run cannot fall inside the grid; the
    build fails if the cut does not leave the grid on top and a shallow key under it.
    """
    lum = a @ np.array([0.2126, 0.7152, 0.0722])
    inked = (lum < HEAT_SPLIT_INK).any(1)
    runs, r = [], 0
    while r < len(inked):
        if inked[r]:
            r += 1
            continue
        s = r
        while r < len(inked) and not inked[r]:
            r += 1
        if s > 0 and r < len(inked):
            runs.append((r - s, s, r))
    assert runs, "the heatmap glyph has no white band between its grid and its key"
    n, s, e = max(runs)
    assert s > 0.6 * len(a) and (len(a) - e) < 0.35 * len(a), (
        f"the widest white band runs over rows {s}-{e} of {len(a)}; that is not the band "
        "between the grid and the key under it")
    return a[:s], n, a[e:]


def draw_heatmap_card(fig, name, x_in, y_in, box_w, box_h):
    """The AI/ML card: the key over the grid, the grid centred on the arrows' line.

    Returns ``(drawn width, grid height, grid ppi)`` in inches and dots per inch.
    """
    a, w_pt, h_pt = load_cartoon(name)
    grid, gap_px, key = split_heatmap(a)
    s = min(box_w / (w_pt / 72.0), box_h / (h_pt / 72.0))      # draw_cartoon's own scale
    w_in = w_pt / 72.0 * s
    per_px = w_in / a.shape[1]
    gh, gap, kh = grid.shape[0] * per_px, gap_px * per_px, key.shape[0] * per_px
    gy = y_in + (box_h - gh) / 2.0
    ky = gy - gap - kh
    ax = ax_at(fig, x_in, gy, w_in, gh)
    ppi = show_art(fig, ax, grid, w_in, gh, name)
    ax.set_zorder(2)
    kax = ax_at(fig, x_in, ky, w_in, kh)
    kppi = show_art(fig, kax, key, w_in, kh, f"{name}:key")
    kax.set_zorder(2)
    assert min(ppi, kppi) >= CARTOON_PPI_FLOOR, (ppi, kppi)
    assert ky >= 0.4 * MM, f"the heatmap's key stands {ky / MM:.2f} mm from the panel top"
    HEAT_PLACED.update(grid=(gy, gh), key=(ky, kh), line=y_in + box_h / 2.0)
    return w_in, gh, ppi


def draw_run_strip(fig, x_in, y_in, w_in):
    """Four stages, left to right, each named for the sub-agent that ran it.

    A card is the author's glyph for the object this stage handed on, then the role with
    its own face and its turn count, then the object itself.  The arrows between the cards
    are the author's own and mean "then".

    Round 19 drew the four cards with no role icon and the role name in grey, and the
    author asked for the roles to be explicit: "make it explicit on how each subagent is
    doing - like Biologist (icon), AI/ML Scientist, and Comp Biologist, as well as the
    orchestrator agent."  Each card now carries the author's own face for its role, keyed
    to that role's :data:`agstyle.AGENT_INK`, with the role name beside it in the same ink.
    That is the mapping panel a and panel b set, so a reader carries it down the figure.

    Blue therefore means the AI/ML Research Scientist across all three panels, and it may
    not also mean something inside this one.  ``ACCENT`` is ``AGENT["aiml"]``, so the two
    constructs that reached an embryo lost the accent they carried through round 19 and are
    marked by tone and weight instead: see :func:`_assert_colour_meanings`.
    """
    n = len(RUN)
    card_w = (w_in - (n - 1) * CARD_GAP) / n
    ax = block(fig, x_in, y_in, w_in, STRIP_H, z=2)
    lines, author_glyphs, faces = [], [], []
    rend = fig.canvas.get_renderer()
    for i, (key, turns, result) in enumerate(RUN):
        left = i * (card_w + CARD_GAP)
        name = ROLE_CARTOON[key]
        if name is None:
            # The biologist's card is two of the author's primitives and one drawn rule.
            assert key == "biologist", key
            pair, _, _ = draw_seed_glyph(fig, x_in + left, y_in, card_w, CARD_GLYPH_H)
            for gname, w_mm, h_mm, ppi in pair:
                author_glyphs.append((key, gname, w_mm, h_mm, ppi))
        elif key == "aiml" and HEAT_KEY_ON_TOP:
            w, h, ppi = draw_heatmap_card(fig, name, x_in + left, y_in, card_w,
                                          CARD_GLYPH_H)
            author_glyphs.append((key, name, w * 25.4, h * 25.4, ppi))
        else:
            w, h, ppi = draw_cartoon(fig, name, x_in + left, y_in, card_w, CARD_GLYPH_H)
            author_glyphs.append((key, name, w * 25.4, h * 25.4, ppi))
        y0 = CARD_GLYPH_H + CARD_AIR
        # The role's own face, on the role line, at the line's own height.  It stands
        # first, so the four faces line up down the left edge of the four cards.
        fw, fppi = draw_role_icon(fig, key, x_in + left, y_in + y0 - ICON_RISE,
                                  ICON_H)
        faces.append((key, ROLE_CARD[key], fw * 25.4, ICON_H * 25.4, fppi))
        # THE ROLE'S NAME, AND NOT ITS TURN COUNT.  The author, 2026-10-27: "what about
        # the 44 turns?  (No need to show the turn numbers...)"  All four come off, and
        # not only the orchestrator's 44 that prompted the question: see
        # :func:`verify_turn_counts` for why dropping one of four would have been worse
        # than dropping all four.
        lines.append((i, ax.text(left + fw + ICON_PAD, y0, say(LABEL[key]),
                                 ha="left", va="top", fontsize=READ,
                                 color=AGENT_INK[key],
                                 fontfamily=FONT_CHAIN if LIGHT_ONLY else EMPH_CHAIN)))
        for j, part in enumerate((result,) if isinstance(result, str) else result):
            lines.append((i, ax.text(left + fw + ICON_PAD, y0 + (j + 1) * CARD_LINE,
                                     say(part), ha="left", va="top", fontsize=READ,
                                     color=STRUCT["text"])))
        if i < n - 1:
            draw_cartoon(fig, ARROW_CARTOON, x_in + left + card_w + (CARD_GAP - ARROW_W) / 2,
                         y_in, ARROW_W, CARD_GLYPH_H)
    # Every glyph in the strip is the author's: round 18 still drew the orchestrator's
    # balloon, because its glyph was chosen for the persona and the author drew no persona
    # icon in the old panel a.  Chosen for the HANDOFF instead, all four exist, and the
    # four faces come out of the author's own panel b cards.
    assert len(author_glyphs) == n + len(SEED_GLYPH) - 1 == len(faces) + len(SEED_GLYPH) - 1, (
        author_glyphs, faces)
    assert set(ROLE_CARTOON) == set(ROLE_CARD) == {k for k, _, _ in RUN}, ROLE_CARTOON
    # Four roles, four distinct inks, and the three that are not black have to separate
    # from each other on the page as well as from the body text they sit among.
    assert len({AGENT_INK[k] for k, _, _ in RUN}) == n, AGENT_INK
    # No card line may run into the arrow band beside it.  It is the one measurement that
    # decides whether a result line fits, and it is taken on the rendered strings.
    fig.canvas.draw()
    over = []
    for i, t in lines:
        x1 = t.get_window_extent(rend).x1 / fig.dpi - x_in - i * (card_w + CARD_GAP)
        if x1 > card_w + CARD_GAP * 0.55:
            over.append(f"{t.get_text()!r} ends {x1 / MM:.1f} mm into a "
                        f"{card_w / MM:.1f} mm card")
    assert not over, "a run-strip line overruns its card: " + "; ".join(over)
    return lines, author_glyphs, faces, card_w


def _grey8(colour):
    """The 8-bit grey *colour* prints as: Rec.709 luminance over linearised sRGB."""
    import matplotlib.colors as mcolors
    c = np.array(mcolors.to_rgb(colour))
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    y = float(lin @ np.array([0.2126, 0.7152, 0.0722]))
    e = 1.055 * y ** (1 / 2.4) - 0.055 if y > 0.0031308 else 12.92 * y
    return int(round(255 * e))


# -------------------------------------------------------------------------- the plot
# Round 20 replaced a one-dimensional dumbbell plot with a two-dimensional scatter, and
# the author asked for it in so many words:
#
#   "the 1D log-gap plot is pretty misleading as it takes up a huge space under the left
#    bottom, whereas it does not convey much information... I think the 2D scatter plot of
#    specificity versus predicted activity (target) is better plot to assess the pareto
#    front."
#
# Both quantities exist per molecule and the run optimised against one of them, so the
# one-dimensional plot was a projection that threw away the axis a reader needs in order
# to ask whether the specificity was bought with activity.  On two axes the question is
# answered by looking: the twenty natural windows trade one against the other along a
# visible front, and every design stands beyond that front on both axes at once.
#
# What the two axes are.  x is T, the predicted activity in the target cell type, which is
# the ranked table's own ``target_mean`` column.  y is the canonical log gap at
# eps = 0.1, recomputed here from T and B by the repository's own
# :func:`canonical_log_gap`.  Neither CSV's own ``log_gap`` column is read for a drawn
# value: ``notochord_ranked.csv`` carries the eps = 0 re-score and
# ``endogenous_rescored_piglet14a.csv`` carries both, and the paper reports eps = 0.1.
# :func:`_assert_canonical_epsilon` and :func:`load_endogenous` check the recomputation
# against the files on every build.

#: The open circle a natural window is drawn as.  Round 21 took the stroke up from 0.50
#: and the diameter from 2.8, against a measured finding of the round-20 review: at 170 mm
#: "the pale natural-window cloud, connecting trajectories, C01/C03 labels, and small
#: Pareto arc become difficult to distinguish".  Every pale mark in the plot is heavier or
#: darker here: this constant, :data:`BASE_MEW`, :data:`FRONT_LW`, and the trajectory
#: hairlines, which round 22 removed instead -- see the note under :data:`BASE_MEW`.
BASE_MS = 3.0
#: THE FORM A NATURAL WINDOW IS DRAWN IN, AND ROUND 26 CHANGED IT FROM A CIRCLE.
#:
#: Two things had to be read off one mark and they are independent of each other: WHAT a
#: sequence is -- a natural window or a design -- and WHETHER it clears the 50 per cent
#: off-target rule.  Fill carried the second, correctly, and size alone carried the
#: first: a window ring was 3.0 pt across and C01's open disc 5.75, a ratio of 1.9.  The
#: round-25 review measured what that costs at 170 mm: "the scatter legend uses a hollow
#: gray circle for failure, while the natural windows also use hollow gray circles with
#: thinner outlines.  At print size, symbol shape does not clearly distinguish failure
#: status from sequence class."
#:
#: So the two readings take two channels.  SHAPE is the class: a square is a natural
#: window, a disc is a design, a cross is a design at round 1.  FILL is the verdict, on
#: both classes alike, which is what lets one key line govern all twenty-six marks.  A
#: square and a circle differ at their corners, which survives a size a stroke-weight
#: difference does not, and the class is keyed where the cloud is named rather than in
#: the key: :func:`draw_scatter` draws this same marker beside the words "natural
#: windows".
BASE_MARK = "s"
#: Round 22 took the stroke from 0.62 to 0.70: the round-21 review named the "hollow
#: natural-window markers" among the marks at risk of disappearing at 170 mm, and the
#: hairlines that were the other half of that finding are gone, so the ink they carried
#: can go here.  The hole still has to survive an uncoated press, which is what holds the
#: stroke at 0.88 rather than taking it further: at 3.0 pt across, a 1.1 pt stroke leaves
#: a 0.8 pt hole and the ring prints as a dot.
#: ROUND 25 TOOK IT FROM 0.78.  The round-24 review: "strengthen the pale data marks ...
#: the pale natural-window marks require close inspection rather than one-look reading."
#: Size cannot pay for that here: :func:`draw_key` asserts that an open design disc stays
#: 1.8 times a window ring across, and the disc cannot grow either, because the two top
#: discs already print 0.31 mm apart against a 0.25 mm floor.  Stroke is the one
#: dimension that is free.
BASE_MEW = 0.88
#: The disc a design's round 100 is drawn as, in points squared, and the cross its round 1
#: is drawn as.  A cross is a different form at any ink, which is what the round-1 marks
#: need: they land inside the natural cloud, where every other mark is a circle.
#:
#: ROUND 25 SEPARATES THE TWO POPULATIONS BY INK AS WELL AS BY FORM.  The round-24
#: review's first finding was that a reader "could conclude that these natural windows
#: were optimized", and its own fix asked to "distinguish the natural reference set with
#: a separate marker or restrained color".  Both marks were ``GREY["mid"]``, so form was
#: carrying the whole distinction inside one intermingled cloud.  A cross is a DESIGN, at
#: round 1, so it takes the designs' own ink -- ``GREY["text"]``, grey 110 -- and the
#: twenty windows keep the restrained grey 140.  :func:`_assert_colour_meanings` measures
#: the pair that is drawn.
ROW100_S = 26.0
ROUND1_MS, ROUND1_MEW, ROUND1_INK = 3.8, 0.9, GREY["text"]
#: NO HAIRLINE JOINS ROUND 1 TO ROUND 100, AND ROUND 23 MEASURED WHY RATHER THAN
#: ASSERTING IT.
#:
#: Round 21 drew the connectors.  The round-21 review cut them: "the scatter's thin
#: diagonal connectors converge and cross among crowded round-1 crosses ... a reader
#: cannot reliably trace each molecule's improvement."  Round 22 removed them.  The
#: round-22 review asked for them back: "Round-1 crosses are anonymous and cannot be
#: matched to their round-100 endpoints ... Connect corresponding starts and endpoints
#: with restrained arrows or consistent identifiers."
#:
#: Two reviews, two opposite instructions, and neither had measured the drawing.  Round
#: 23 drew them, measured them and took them out again on the numbers:
#:
#: * **As straight chords.** Four of the five segments cross another, and the crossing
#:   between ``ISM_NOTO16_C02_noto_v2`` and ``ISM_NOTO16_C03_foxa2`` is at 4.6 degrees.
#:   Two lines that meet at 4.6 degrees run together for about a centimetre of a 42 mm
#:   axis, and a reader who follows one through that junction has no way to know which
#:   one they left on.
#: * **As the optimiser's real paths.** The five 100-round trajectories are in
#:   ``ism_csv``; drawn in these two axes they cross each other 164 times, the shallowest
#:   at 3.1 degrees, because the greedy optimiser's T and log gap are not monotone in the
#:   round and all five wander through the same corridor.
#:
#: So the pairing the round-22 review asked for is not available in this projection at
#: this size, by either construction.  :func:`draw_scatter` still computes the chord
#: crossings on every build, prints them, and ASSERTS THAT THE REASON STILL HOLDS: if a
#: future run's five molecules separate, :data:`TRACE_ANGLE_MIN` fails and the next
#: round draws the lines.  A check that cannot fail is not a check, and this one can fail
#: in the direction that would change the picture.
#:
#: What the plot says instead is what it can support.  The crosses are a population --
#: five optimisations that started where the natural windows are -- and the key names
#: them as one: see :data:`TRACE_NAME`.  The weight is kept here for the key, which draws
#: no connector either.
TRACE_LW, TRACE_INK = 0.5, GREY["band"]
#: The shallowest angle, in degrees, at which two trajectories could meet and still be
#: followed through the junction.  The measured minimum is 4.6, so no connector is drawn.
TRACE_ANGLE_MIN = 8.0
#: The staircase that draws the natural windows' own Pareto front.  Round 23 took it from
#: 0.85: the round-22 review found that at 170 mm the "natural-window outlines, and the
#: small Pareto arc also lose prominence", and the staircase is the mark that carries the
#: one trade-off the plot contains.
FRONT_LW = 1.0
#: The ink a molecule that reached no embryo carries, for its disc and for its own name.
#:
#: Tone is this panel's "reached an embryo" cue, because ``ACCENT`` is ``AGENT["aiml"]``
#: and the run strip spends it on a role name.  Round 20 set the dim side at
#: ``GREY["mid"]``, grey 140, and the review found those names hard to read at 170 mm.
#: ``GREY["text"]`` is grey 110, so the pair separates by 75 levels against the 105 that
#: cost the legibility and against the 31 the accent gave.
#: :func:`_assert_colour_meanings` measures the pair that is actually drawn.
DIM = GREY["text"]

#: The axes, in the units they carry.  Both start at zero, because the plot's whole
#: statement is a direction -- up and to the right is better on both axes -- and a Pareto
#: picture whose origin is cropped lets a reader read a ratio off a position.  The ends
#: are asserted against the data on every build.
#: ROUND 23 TIGHTENED BOTH.  The image block took 4 mm of width off this column, and at
#: 1.26 the two top discs printed 0.16 mm apart against a 0.25 mm floor: they are 0.061 of
#: T and 0.020 of log gap apart, so what separates them on paper is the scale.  Each limit
#: leaves under 12 per cent of its axis past the last mark, which is what the dead-axis
#: check allows, and the origin is still on both.  The y axis keeps its head room: the
#: enlarged Pareto arc and the name of the molecule it rings both stand above that disc,
#: and :func:`draw_scatter` measures the white between the three.
XLIM = (0.0, 1.18)
YLIM = (0.0, 1.56)
XTICKS = (0.0, 0.3, 0.6, 0.9)
YTICKS = (0.0, 0.5, 1.0, 1.5)
#: What the y axis says it is.  The arithmetic IS the statement of the epsilon: the paper
#: reports the log gap at eps = 0.1 and this is that quantity written out, so the axis
#: cannot be read as the eps = 0 re-score that appears in Methods.
YLABEL = "specificity: ln(T+0.1) − ln(mean B+0.1)"
XLABEL = "T, predicted notochord activity"
#: The one letter the axes do not define between them.  x names T and y uses it; B appears
#: only inside the y label's arithmetic, so this is where it is said what B is.
#:
#: ROUND 25 DROPS "mean of", two words the y axis above it already prints: the label reads
#: ``ln(mean B+0.1)``, so the averaging is stated there and this line only has to say what
#: the letter stands for.  The two words pay for the seed genes on the biologist's card.
AXIS_TB = "B: 24 background cell types"
#: What an open mark means, printed once in the key.  It is the whole key to the plot's
#: fill: a mark is open when its molecule's strongest background cell type reaches half
#: the target activity, which is ``passes_50pct`` in ``notochord_ranked.csv`` and
#: ``passes_50pct_rule`` in the re-scored windows.  :func:`_assert_open_means_fail` proves
#: the two are the same rule on every build, so this one line keys the twenty open rings,
#: C01's open disc and the four filled ones.
#:
#: It says "worst background" and not "off-target", which is a standing fix for a second
#: statistic hiding behind one letter: the y axis carries the MEAN over the 24 background
#: tracks and this rule is about the single WORST of them.
OPEN_KEY = "fails: worst background ≥ 50% T"
#: The two words that name the grey cloud, and the two that name the staircase through
#: its upper-left corner.  BOTH ARE IN THE KEY as of round 22, and the plot carries no
#: in-plot label for either.
#:
#: The round-21 review, on the two fronts: "the staircase through natural windows and the
#: arc around random start 42 share the legend label 'Pareto front'.  Random start 42
#: appears to exceed every other endpoint on both axes, so the staircase cannot represent
#: the combined frontier."  It cannot, and it never did: the staircase is the front of the
#: twenty windows and the arc is the front of all twenty-five points, which is one
#: molecule.  One name over two marks said they were one thing.  Each mark now carries its
#: own name, drawn beside it, and the window ring stands in the key next to the open disc
#: it was being confused with, which is the round-21 review's other finding about these
#: marks.
#:
#: ROUND 24 TAKES BOTH OUT OF THE KEY AND PUTS THEM ON THE CLOUD THEY NAME.  The round-23
#: review: "the lower-left legend is particularly dense ... Reduce annotation volume and
#: use the recovered space to enlarge essential labels and symbols."  Two of the key's
#: five lines were spent decoding marks that stand alone in an empty corner of the plot
#: with nothing to confuse them with, which is the case a direct label is for.  They are
#: now one two-line note in the white to the right of the cloud, with a leader from the
#: second line to the staircase, and the key is four lines.  ``their`` is what binds the
#: second line to the first: the staircase is the front of THOSE twenty windows and not
#: of the plot, which is the distinction the round-22 review asked the panel to keep.
#:
#: ROUND 27 PUTS THE WORD "PARETO" ON THE STAIRCASE, WHICH IS THE ONLY FRONT DRAWN IN THE
#: PLOT.  The round-26 review: "the label 'Pareto front, 1/25' identifies a single
#: dominating point, not a visible activity-specificity trade-off.  The only drawn
#: frontier belongs to the natural windows ... Identify the natural-window staircase as a
#: baseline-only frontier."  That is what it is, and the plot drew it without ever using
#: the word on it, while the word stood on a single disc 40 mm away.  The two labels
#: swap jobs here: the staircase is named as the baseline's Pareto front, with ``their``
#: still binding it to the twenty windows above it, and the disc is named by what the
#: build measures about it -- see :data:`FRONT_NAME`.  One word, and the panel pays for
#: it out of the budget's last slot.
BASE_NAME = "natural windows"
FRONT_BASE_NAME = "their Pareto front"
#: What the five crosses are keyed as.  "all five" is the whole of the claim they carry:
#: every optimisation started inside the cloud the twenty natural windows make, which the
#: build measures per molecule and prints.  It is NOT a claim that a reader can tell which
#: cross is which, and the two words are there so that a reader stops looking: see
#: :data:`TRACE_ANGLE_MIN` for the measurement that says the pairing is not available.
#:
#: ROUND 24 SAYS ``unpaired`` IN SO MANY WORDS.  The round-23 review: "the scatter shows
#: five round-1 crosses and five labeled round-100 endpoints, but there is no identity
#: mapping between them ... otherwise explicitly identify the crosses as an unpaired
#: starting distribution."  That is the second of the two fixes it offered and it is the
#: one the drawing can keep: see :data:`TRACE_ANGLE_MIN` for the measurement that refuses
#: the first.  "all five" said how many and left a reader looking for which; "unpaired"
#: says there is no which, which is the honest statement and the same three words.  What
#: What the plot draws INSTEAD of a per-molecule pairing is nothing: see the block
#: under this one for the arrow rounds 23 and 24 drew there and round 25 took out.
#:
#: ROUND 26 NAMES THE SET BEFORE IT REFUSES THE PAIRING.  The round-25 review read
#: "unpaired" as a confession rather than as a statement: "round-1 crosses are explicitly
#: unpaired, while round-100 points have construct identities; a reader cannot determine
#: which starting point produced which endpoint."  A reader who cannot pair them should
#: at least know they are the SAME FIVE MOLECULES and not a sixth population, which is
#: the one thing the old string left open and the thing that decides how the plot is
#: read: five optimisations that began inside the natural cloud, not a selection out of
#: it.  :func:`draw_scatter` asserts the count against the rows being plotted.
#: ROUND 28 PUTS "after" IN FRONT OF IT, on the same correction.  The cross is the state
#: AFTER the first accepted substitution, which is the first state any file scores; the
#: starting sequence is scored nowhere and the panel may not claim the cross is it.  One
#: word carries the whole distinction.
TRACE_NAME = "after round 1: same 5, unpaired"
#: What the filled disc is, in the key.  See :func:`draw_key` for the trace that refuses
#: "round 100".
ROUND100_NAME = "best of 100 rounds"
# NO ARROW RUNS ACROSS THIS PLOT, AND ROUND 25 TOOK THE LAST ONE OUT.
#
# Rounds 23 and 24 drew one pale band from the centroid of the five round-1 crosses to
# the centroid of the five round-100 discs, with "100 rounds" set along it.  It was a
# population statement and it was true: every molecule is higher on both axes at round
# 100 than at round 1, which :func:`draw_scatter` still asserts per molecule and
# :func:`main` still prints.
#
# What it looked like is the thing that matters, and the round-24 review measured it:
# "the diagonal '100 rounds' arrow rises from just above overlapping round-1 crosses and
# natural-window circles toward the final designs.  A reader could conclude that these
# natural windows were optimized or that starting and final points are matched."  Both
# readings are false and the drawing invited both, because the arrow's tail stands in a
# cloud whose marks belong to two populations and a line from a cloud to a point is read
# as a path.  A statement about centroids cannot be told from a trajectory by looking,
# which is the test a mark on a scatter has to pass.
#
# The round count did not leave the panel with it: the AI/ML Scientist's own card says
# "100 rounds", directly above this plot, which is where the run states what the run did.
# The two tokens the arrow's label gave back pay for the seed genes on the biologist's
# card.
#: Where the cloud's own two-line note stands, in data units, and the leading between its
#: two lines.  It sits in the white to the RIGHT of the cloud: no window reaches T 0.51
#: and no design falls under a log gap of 1.1, so the quarter at x > 0.55, y < 0.5 holds
#: no mark at all.  :func:`draw_scatter` measures the note against every drawn mark.
#: Where the cloud's own two-line note stands, in data units, and the leading between its
#: two lines.  It sits in the white to the RIGHT of the cloud: no window reaches T 0.51
#: and no design falls under a log gap of 1.1, so the quarter at x > 0.55, y < 0.5 holds
#: no mark at all.  :func:`draw_scatter` measures the note against every drawn mark.
#: ROUND 28, SECOND PASS, DROPPED IT BELOW THE STAIRCASE.  At y 0.305 the square that
#: keys the cloud stood above and to the right of the staircase's last corner, and the
#: review read it as a datum: "the Pareto staircase descends to approximately (0.50,
#: 0.25), although a natural-window square near (0.54, 0.31) is above and to its right.
#: The former cannot be Pareto-optimal when both axes are maximized."  It cannot, and the
#: mark it was reading is not a window: it is the key's own square, drawn beside the
#: words it keys.  The build already asserted that the mark stands clear of the cloud's T
#: range; what it did not assert is that it stands clear of the cloud's own FRONT, which
#: is the thing a reader checks it against.  It does now, below.
CLOUD_LABEL, CLOUD_LEAD = (0.575, 0.185), 0.100
#: The white between the window square and the first word it keys, in points.  It is the
#: same air :data:`KEY_MARK_PAD` gives the key's own marks, so the two read as one habit.
CLOUD_MARK_GAP = 2.6
# THE DUPLICATE-ROW LINE, AND WHY THE PAGE NO LONGER CARRIES IT.
# The arithmetic between the ranked table and the plot, printed because a reader who was
# told six designs counts five discs.
#
# The round-20 review opened with it as a blocker: "the text says '4 of 5 designs pass'; I
# also count only five round-100 design endpoints.  The required result is five passing
# designs out of six."  Both counts are right and they count different things.
# ``notochord_ranked.csv`` holds six ROWS, of which five pass the 50 per cent rule, and
# that is the "5 of 6" on the author's own run card 4.  Two of those rows are one
# molecule: ``ISM_random_seed_777`` is byte-identical to ``ISM_random_seed_42`` because
# the generator's seed is hardcoded, so five MOLECULES reach the plot and four of them
# pass.  Round 20 made that a caption fact and the review could not reconcile the panel
# without it, which is the test a caption fact fails.  :func:`draw_key` re-derives both
# numbers from the rows being drawn, and :func:`load_designs` proves the duplication.
#
# ROUND 23 TOOK THE LINE OFF THE PAGE, and the condition that made it necessary is gone
# with it.  What the round-20 review could not reconcile was two counts on one panel:
# the key said five and the comp biologist's card said "5 of 6".  The card does not say
# that any more, so six appears nowhere on the page and there is no pair to reconcile.
# The key's count line carries the round-22 review's own word, ``distinct``, which is
# what a reader needs in order to go to the six-row table and find five molecules.  The
# four tokens this freed are what paid for the version on the three C02 row labels.
#: THE ONE MOLECULE NOTHING DOMINATES IS NAMED ON ITS OWN DISC, AND NO MARK IS DRAWN ON
#: IT.  Round 25 took out the arc.
#:
#: The front over all 25 points is a single molecule, because ``ISM_random_seed_42`` is at
#: least as good as every other point on both axes and strictly better than each on one.
#: Rounds 21 to 24 said so with a ring, then an arc, then a larger arc, and three reviews
#: in a row measured the same defect in it.  Round 22: "the designed Pareto front is
#: represented by a tiny arc."  Round 24: "its tiny Pareto arc is difficult to identify
#: ... replace the tiny Pareto arc with a direct annotation."
#:
#: The arc could not grow, and that was never a drafting choice: the disc stands at 0.948
#: of the x axis, so 2.2 mm of page lies between it and the frame, and an arc wider than
#: that is cut into an open hook.  Widening the axis to make room moves the two top discs
#: 0.3 mm closer and they already print 0.31 mm apart.  A mark that cannot be drawn at a
#: readable size is the wrong mark.
#:
#: What replaces it is the review's own fix: the words stand on the disc, on the same
#: baseline as the molecule's name and ending where the name's own baseline ends, so the
#: label reads "random start 42  Pareto front" into the mark.  The space the arc needed
#: above the disc is what the second string now uses.  Set on exactly one point of
#: twenty-five, next to a cloud whose own staircase is labelled "their front", it says
#: the shape of the result: the front over everything is one design, and the only
#: trade-off on the page is the natural windows'.
#:
#: ROUND 26 PUTS THE MEASURED COUNT IN THE LABEL.  The round-25 review: "'Pareto front'
#: points toward random start 42, which appears better than every other design on both
#: axes.  No target-activity versus specificity trade-off is visible ... If random start
#: 42 is the sole nondominated design, label it accordingly; do not imply a multi-design
#: trade-off that these points do not show."  The finding is right and the drawing was
#: already honest -- :func:`draw_scatter` asserts that the front over all twenty-five
#: points has exactly one member -- but two words that name a SET, set beside one disc,
#: leave a reader looking for the rest of the set.  "one point" is the measured length of
#: that set, so the label states what the assert proves, and the only staircase on the
#: page is the twenty natural windows' and says "their front" on itself.
#:
#: IT IS A FRACTION AND NOT A PHRASE, FOR TWO REASONS.  The measure: this string and the
#: molecule's own name share one baseline that ends 1 mm right of a disc standing at
#: 0.948 of the x axis, so the pair has about 41 mm of which the name takes 20.  "Pareto
#: front, one point" is 26 mm and runs off the left of the plot, and the space above the
#: disc cannot take a second line either: the dead-axis check holds the y limit at 1.56
#: and the disc sits at 1.404.  The idiom: the key two blocks up already reads "4/5
#: distinct designs pass, 0/20 windows", so a reader of this panel has met the form, and
#: the fraction names the denominator the phrase left out.  Both numbers are checked
#: against the points being plotted, in :func:`draw_scatter`.
#:
#: ROUND 27 STOPS CALLING ONE DISC A FRONT AND SAYS WHAT THE BUILD MEASURES INSTEAD.
#:
#: The round-26 review: "random start 42 sits above and to the right of every other
#: candidate; the label 'Pareto front, 1/25' identifies a single dominating point, not a
#: visible activity-specificity trade-off ... If these are the complete data, describe
#: dominance rather than suggesting a trade-off that is not present; do not manufacture
#: one."
#:
#: Three rounds have now tried to make a set-name do a dominance statement's work, and
#: the fraction was the last of them: a reader who meets the words "Pareto front" beside
#: one mark looks for the rest of the front, and the only staircase on the page belongs
#: to the natural windows.  So the two labels trade jobs.  The word "Pareto" goes to the
#: staircase, which is a front with three corners and a visible trade-off -- see
#: :data:`FRONT_BASE_NAME` -- and this disc carries the plain statement of what the
#: build proves about it.
#:
#: WHAT IT CLAIMS IS STRICTLY MORE THAN "NONDOMINATED", AND IT IS ASSERTED AS SUCH.
#: ``ISM_random_seed_42`` is not merely unbeaten: its T and its log gap are each strictly
#: greater than those of every one of the other 24 points, designs and natural windows
#: alike.  :func:`draw_scatter` checks that point by point before this string is drawn,
#: and checks that the number in it is the count of the other points, so a run in which
#: some molecule ties or overtakes it fails the build rather than printing a false verb.
#: The count also names the denominator the key implies two blocks up: 5 distinct designs
#: and 20 windows are 25 marks, of which this is one and the other 24 are beaten.
#:
#: "THE OTHER" IS ONE WORD AND IT BUYS THE ONLY READING THE PANEL WANTS.  This figure
#: prints the number 24 twice: here, and under the x axis in "B: 24 background cell
#: types".  Set as "beats all 24", the label leaves a reader to pick a referent, and the
#: only other 24 on the page is a set of cell types.  "the other" pins it to the marks in
#: this plot, which is what the assert measures and what the key's own "4/5 ... 0/20"
#: adds up to.  The word is the one the budget went up by: see :data:`WORD_BUDGET`.
#: ROUND 28, SECOND PASS: NO NUMBER IN IT.  Round 27 wrote "beats the other 24" and put
#: "the other" in front of the count so a reader would not read it against the 24 of "B:
#: 24 background cell types".  Two of the three reviews still did: "'the other 24' could
#: mean competing sequences", "'24' refers to background cell types only in the distant
#: axis footnote".  The count was never the claim -- the claim is dominance, which
#: :func:`draw_scatter` proves point by point on every build -- so the number comes off
#: and the words say what was proved.
FRONT_NAME = "beats every other point"
#: The white between the molecule's name and :data:`FRONT_NAME` on their shared baseline,
#: in points.  Two entries on one line need more air between them than between the words
#: inside either, or they read as one five-word string.
FRONT_NAME_GAP = 4.5
#: The arrowhead at the far end of each spine, in points across.  It is chrome: it takes
#: the spine's own grey 180 and it is the only mark in the plot that is not a datum.
SPINE_TIP_MS = 3.2
#: THE MARK THAT SAYS A MOLECULE WAS BUILT, and the author asked for it on 2026-10-27:
#: "we can highlight some sequences on the scatter plot that we decided to test ... so the
#: scatter answers 'which of these did you build?'"
#:
#: Rounds 20 to 27 said it in the middle column only: the plot named five molecules and a
#: reader had to cross 25 mm of page to the shipped list to learn that three of them were
#: ordered.  The ring is a THIRD channel on a disc, and it had to be one, because the two
#: the plot already uses are spoken for: SHAPE is the class -- square, disc, cross -- and
#: FILL is the 50 per cent off-target verdict.  A ring stands clear of both, outside the
#: disc's own edge, and it is drawn on the three molecules the run shipped and on no
#: other.
#:
#: TONE INSIDE THE RING IS THE PANEL'S OWN AND IS NOT A SECOND STATEMENT.  A shipped
#: molecule that reached an embryo takes ``STRUCT["text"]`` and one that did not takes
#: :data:`DIM`, which is the same pair the molecule's own name takes beside the disc, the
#: shipped list takes in the middle column and the plate takes over the photographs.  So
#: the ring says BUILT and the ink says IMAGED, and neither word is spent twice.
#:
#: All three shipped molecules clear the off-target rule, so every marked disc is a filled
#: disc and the mark never has to be told from the open-disc fill: :func:`draw_scatter`
#: asserts that.
#:
#: WHY IT IS A CARET UNDER THE DISC AND NOT A RING AROUND IT.  A ring was drawn first and
#: measured: the two shipped discs at the top of the plot stand 3.20 mm apart centre to
#: centre in the widest of the three layouts and 2.48 mm in the narrowest, against a disc
#: 2.03 mm across.  A ring that reads as a ring needs about 3 mm, so two of them would
#: have met and the cluster would have printed as one figure-of-eight.  The caret stands
#: OUTSIDE the mark it points at, which is what keeps it off the plot's two encoding
#: channels: it is a pointer, not a datum, and nothing in the data area is a triangle.
#: Its drop and its clearance from every other disc are measured on the page below.
#: ROUND 28, SECOND PASS: THE CARET TOUCHES ITS DISC.  It stood 0.3 mm clear of it in the
#: first render and all three reviews read the same thing off all three layouts -- "the
#: built triangles sit below the discs at separate specificity coordinates ... they
#: resemble additional measurements with lower specificity".  A mark floating under a
#: datum on a scatter IS a datum; a mark touching one is a pointer.  So the drop is the
#: disc's own radius plus half the caret, which puts the caret's apex on the disc's edge,
#: and :func:`draw_key` keys the PAIR rather than the caret alone -- a lone triangle in a
#: legend teaches a reader that a triangle is a kind of point.
BUILT_MS = 2.8
BUILT_DROP = math.sqrt(ROW100_S / math.pi) + BUILT_MS / 2.0
#: What the key calls it: one word, and it is the tag over the column that draws what was
#: built, so a reader who meets the mark and then the tag meets one word twice rather than
#: two words once.
BUILT_KEY = "built"
#: WHAT THE PLOT'S TWO TONES MEAN, SAID ON THE PAGE FOR THE FIRST TIME.
#:
#: A dark mark is a molecule whose photographs are on this plate and a mid-grey one is a
#: molecule whose are not, and that has been the convention since round 20 on the discs,
#: on the five names beside them and on the shipped list.  It was never stated: the join
#: was meant to be made by reading the same construct name twice.  Three reviews in a row
#: found the gap -- "the legend ... never explains the dark-versus-gray distinction",
#: "nothing explicitly explains that the two black designs are the ones shown in
#: microscopy" -- so the key now carries it, as a second built entry in the darker tone.
#: Two words, and they are the four the dominance sentence gave back: see
#: :data:`FRONT_NAME`.
SHOWN_KEY = "shown below"
#: Where the leader under :data:`FRONT_NAME` starts and ends, as multiples of the disc's
#: own radius measured up from its centre.  It stops on the disc's edge and it starts
#: under the baseline of the words, so it is about 0.7 mm of hairline and it exists to
#: say which of two touching discs the label belongs to.
FRONT_TICK = (1.05, 1.70)
#: Where each design's name stands relative to its own disc, in points, and how the string
#: is anchored.  It is a layout choice and it is declared here rather than computed,
#: because no rule derives it: what IS derived, on every build, is that no two of the five
#: name boxes overlap, that none of them overlaps a mark, and that none leaves the axes.
#: See :func:`draw_scatter`.
#:
#: ``ISM_random_seed_42`` and ``ISM_NOTO16_C02_noto_v2`` stand 0.060 of T and 0.020 of log
#: gap apart, which is about one disc diameter, so their two names go opposite ways.
#: THE AUTHOR'S NAMES FOR THE FIVE DESIGNS IN THE PLOT, and where the author set them, both
#: read off the Illustrator composite of 2026-11-07 (Fig_agent_architecture.pdf): the
#: offset is from the disc's centre to the anchor, in points, as the PDF places them.  The
#: plate and the shipped list keep the build's names.  C01 keeps its own.
PLOT_LABEL = {"ISM_random_seed_42": "random 42", "ISM_NOTO16_C02_noto_v2": "noto_C02",
              "ISM_NOTO16_C03_foxa2": "noto_C03", "ISM_NOTO16_C01_tbxta": "C01",
              "ISM_random_seed_1337": "random 1337"}
#: THE AUTHOR'S NAMES ARE THE PANEL'S NAMES.  2026-11-10, asked which set to keep: "Use
#: 'noto_C02 and random 42' in the current version."  The shipped list and the plate take
#: the plot's names, so one construct has one name across the panel; C03 becomes noto_C03
#: and random start 1337 becomes random 1337 by the same rule.  DESIGN is rewritten here,
#: at import, so every reader of a design's name -- the row order, the list, the plate,
#: the checks -- sees the one set.
if AUTHOR_LABELS:
    for _k, _v in list(DESIGN.items()):
        DESIGN[_k] = (PLOT_LABEL[_k],) + tuple(_v[1:])
AUTHOR_OFFSET = {"ISM_random_seed_42":     (7.3, 4.8, "right", "bottom"),
                 "ISM_NOTO16_C02_noto_v2": (-4.1, 0.35, "right", "center"),
                 "ISM_NOTO16_C03_foxa2":   (-4.6, 0.85, "right", "center"),
                 "ISM_random_seed_1337":   (-4.9, -1.8, "center", "top")}
#: The author's one label on the natural windows: two lines to the right of the staircase's
#: last riser, with a short leader from the riser's top.  Offsets in points from the riser's
#: top, as measured on the composite.
FRONT_LABEL = ("pareto front", "(endogenous sequences)")
FRONT_LABEL_AT, FRONT_LABEL_LEAD = (6.45, -0.45), 8.4
FRONT_LEADER = ((0.95, 0.4), (6.35, -2.8))
LABEL_OFFSET = {
    # Back to 5.0 in round 25, from 9.5: the arc the name was lifted over is gone, so the
    # name comes back down onto its own disc and :data:`FRONT_NAME` stands on the same
    # baseline to its right.  :func:`draw_scatter` shifts this entry's x by the width of
    # that string, which it measures on the rendered glyphs rather than guessing.
    "ISM_random_seed_42":     (3.0, 5.0, "right", "bottom"),
    "ISM_NOTO16_C02_noto_v2": (-6.5, 0.0, "right", "center"),
    # It stood to the RIGHT of its disc until round 23.  The x axis lost 4 mm to the image
    # block and tightened to 1.18, which put this disc 5 mm from the axis's right edge and
    # its name off the page.  To the left it clears C02 v2's name by 4.7 mm of baseline.
    "ISM_NOTO16_C03_foxa2":   (-6.5, 0.0, "right", "center"),
    "ISM_NOTO16_C01_tbxta":   (-6.5, 0.0, "right", "center"),
    # ROUND 28 DROPS THIS ONE BELOW ITS OWN DISC.  Square, the plot is 47 mm across in
    # the narrowest of the three layouts where it was 46 x 74 before, so the five discs
    # keep their x and lose two fifths of their y.  Set on its own baseline this name
    # printed 0.35 mm under C01's disc, against a 0.5 mm floor, and the build failed on
    # it.  Below its disc it has the plot's empty middle under it and nothing to meet.
    "ISM_random_seed_1337":   (-6.5, -5.0, "right", "top"),
}
#: How far the plot's one in-plot name stands off the ink it names, in points.
NOTE_PAD = 5.0
#: The white the plot's own strings carry under them, in points of stroke.
#:
#: Five hairlines cross the plot, one per molecule, and at 1.4 mm wide and grey 212 they
#: are the right weight for what they are; they are also the only ink in the panel that
#: can run through a glyph, and one of them ran through the "3" of "random start 1337".
#: A string is laid over the page, not under it, so what it needs is paper under it.
HALO_FX = [matplotlib.patheffects.withStroke(linewidth=2.2, foreground="white")]
#: The least white two drawn marks may print between them, in millimetres, and the least
#: a name may keep off a mark.  Both are measured on the placed objects.
MARK_WHITE_MM = 0.25
NAME_CLEAR_MM = 0.5
#: How far under the axes the line that defines B sits, in inches.  It clears the x axis
#: label, and :func:`draw_scatter` measures the white between the two.
TB_DROP = 0.300
#: The axis furniture with no footnote: ticks, tick labels and the x label.  Measured on
#: the 2026-11-09 build; :func:`main`'s bottom-edge assert holds it to the plate.
AXIS_FURNITURE_LEAN = 0.290
#: The width of the column the y tick labels and the y axis label stand in.  The scatter's
#: axes take what is left of the block.
YAXIS_W = 0.300


def pareto_front(points):
    """The non-dominated members of *points*, as ``[(key, x, y), ...]`` sorted by x.

    A point is dominated when another point is at least as good on both axes and strictly
    better on one.  Both axes are maximised here: more predicted activity in the target
    cell type, and more specificity.
    """
    out = [p for p in points
           if not any(q[1] >= p[1] and q[2] >= p[2] and (q[1] > p[1] or q[2] > p[2])
                      for q in points)]
    return sorted(out, key=lambda p: p[1])


def staircase(front):
    """The attainment staircase of a Pareto *front*: right, then down, point to point."""
    xs, ys = [front[0][1]], [front[0][2]]
    for _, x, y in front[1:]:
        xs += [x, x]
        ys += [ys[-1], y]
    return xs, ys


def draw_scatter(fig, x_in, y_in, w_in, h_in, mol, base):
    """Specificity against predicted target activity, for every molecule the run scored.

    What is on the page, and what each mark is for.

    * **Twenty natural notochord windows**, open grey circles.  They are the population a
      designed element has to beat, re-scored on this run's own scaffold and oracle
      checkpoint in the designs' own SLURM job, and :func:`load_endogenous` refuses to
      draw them unless all three strings match.
    * **Their own Pareto front**, a grey staircase through the three of them that nothing
      else dominates.  This is where the trade-off is: across those three, T rises from
      0.287 to 0.502 while the log gap falls from 0.484 to 0.247.  A natural window buys
      activity with specificity, and the staircase is the shape of that purchase.
    * **Round 1 of each optimisation**, a grey cross.  Round 22 cut the hairline that
      joined each cross to its own round-100 disc: the five lines converged and crossed,
      and a reader could not trace one.  What the crosses carry is a population statement
      -- the five optimisations started where the natural windows are, so the designs are
      not a selection from a better population -- and the build measures it per molecule
      and prints it rather than flattening it to a claim.
    * **Round 100**, a disc.  Filled when the molecule clears the 50 per cent off-target
      rule, open when it does not; dark when the construct reached an embryo, mid grey
      when it did not.
    * **The front over everything**: one point, and the panel no longer calls it a front.
      ``ISM_random_seed_42`` is strictly above and to the right of all 24 other points,
      so the Pareto front of the whole plot is a single molecule with no trade-off in it.
      What stands on that disc is the dominance statement the build measures, and the
      word "Pareto" stands on the staircase, which is the one front the plot draws: see
      :data:`FRONT_NAME` and :data:`FRONT_BASE_NAME`.

    WHICH WAY IS BETTER IS DRAWN ON THE AXES THEMSELVES.  Both quantities are maximised,
    and the round-24 review asked the plot to "explain the optimization directions
    graphically".  A second arrow inside the data is what round 24 was criticised for, so
    the statement goes on the chrome: each spine carries an arrowhead at its far end, so
    up and to the right is better and no mark in the data area says it.

    The two names inside the axes are the only strings the plot places at a data position,
    and :func:`main` measures both against the axes they sit in.
    """
    ax = ax_at(fig, x_in + YAXIS_W, y_in, w_in - YAXIS_W, h_in, frame=True)
    tidy(ax, keep=("bottom", "left"))
    # The spine is chrome and the type under it is read, so the two take different inks.
    # Round 11 gave both GREY["text"] and the axis's own ticks printed darker than the
    # twenty windows standing above them.
    for side in ("bottom", "left"):
        ax.spines[side].set_color(GREY["rule"])
    ax.tick_params(color=GREY["rule"], labelcolor=STRUCT["text"], labelsize=READ)
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    ax.set_xticks(list(XTICKS))
    ax.set_yticks(list(YTICKS))
    # An arrowhead at the far end of each spine, in the spine's own ink, so that "both
    # axes are maximised" is on the page without a word and without a mark among the
    # data.  They sit at the corners the spines already reach, drawn unclipped.
    for mk, xy in ((">", (XLIM[1], YLIM[0])), ("^", (XLIM[0], YLIM[1]))):
        ax.plot([xy[0]], [xy[1]], marker=mk, ms=SPINE_TIP_MS, mfc=GREY["rule"],
                mec=GREY["rule"], clip_on=False, zorder=2)

    pts_x = [r["T"] for r in mol] + [r["T1"] for r in mol] + [b["T"] for b in (base or [])]
    pts_y = [r["G"] for r in mol] + [r["G1"] for r in mol] + [b["G"] for b in (base or [])]
    assert XLIM[0] <= min(pts_x) and max(pts_x) < XLIM[1], (XLIM, min(pts_x), max(pts_x))
    assert YLIM[0] <= min(pts_y) and max(pts_y) < YLIM[1], (YLIM, min(pts_y), max(pts_y))
    # No stretch of either axis may carry no mark.  The ceiling is a tenth of the axis,
    # which on a 48 mm x axis is 5 mm of ruler past the last point.
    assert (XLIM[1] - max(pts_x)) / (XLIM[1] - XLIM[0]) < 0.12, "dead axis at the right"
    assert (YLIM[1] - max(pts_y)) / (YLIM[1] - YLIM[0]) < 0.12, "dead axis at the top"

    arts, names, in_plot = [], [], []

    # 1. The natural cloud.
    if base:
        ax.plot([b["T"] for b in base], [b["G"] for b in base], marker=BASE_MARK,
                ls="none", ms=BASE_MS, mfc="none", mec=GREY["mid"], mew=BASE_MEW,
                zorder=2)
        front = pareto_front([(b["name"], b["T"], b["G"]) for b in base])
        assert len(front) >= 2, f"the natural windows have no trade-off to draw: {front}"
        # The front has to run the way a trade-off runs: as T rises the log gap falls.
        assert all(a[2] > b[2] for a, b in zip(front, front[1:])), front
        fx, fy = staircase(front)
        ax.plot(fx, fy, ls="-", lw=FRONT_LW, color=GREY["mid"], zorder=1,
                solid_capstyle="butt")
        # THE CLOUD AND ITS FRONT ARE NAMED WHERE THEY STAND, which is round 24's answer
        # to "the lower-left legend is particularly dense".  Two key lines decoded two
        # marks that sit alone in the plot's emptiest corner with nothing to be confused
        # with; a direct label is what that case is for.  The note stands to the right of
        # the cloud -- no window reaches T 0.51 -- and the leader runs from its second
        # line to the staircase, so "their" has a referent a reader can see.
        lx, ly = CLOUD_LABEL
        # THE CLASS MARK HANGS IN FRONT OF THE WORDS IT KEYS.  Round 26 split the two
        # readings of a mark -- what a sequence is, and whether it passes -- onto shape
        # and fill (see :data:`BASE_MARK`), and a shape a reader has to learn has to be
        # shown once.  It is shown here and not in the key, because the cloud is already
        # named here and a key line would decode a mark that stands beside its own name.
        # The offset is measured off the axes, not typed: half a marker plus the gap.
        _half = (ax.transData.inverted().transform(
            ax.transData.transform((0.0, 0.0))
            + np.array([BASE_MS / 144.0 * fig.dpi, 0.0]))[0])
        _gap = (ax.transData.inverted().transform(
            ax.transData.transform((0.0, 0.0))
            + np.array([CLOUD_MARK_GAP / 72.0 * fig.dpi, 0.0]))[0])
        if not AUTHOR_LABELS:
            ax.plot([lx - _half - _gap], [ly], marker=BASE_MARK, ls="none", ms=BASE_MS,
                    mfc="none", mec=GREY["mid"], mew=BASE_MEW, zorder=5)
            cloud_mark = (lx - 2 * _half - _gap, lx - _gap)
            assert cloud_mark[0] > max(b["T"] for b in base), (
                f"the window key mark stands at T {cloud_mark[0]:.3f}, inside the cloud it "
                f"keys (the rightmost window is at {max(b['T'] for b in base):.3f})")
            # AND IT STANDS UNDER THE FRONT IT KEYS.  A mark to the right of the cloud is
            # still read as a window, so if it also sits above the staircase's last corner a
            # reader finds a non-dominated window outside the front and the front is wrong.
            # See :data:`CLOUD_LABEL` for the review that found exactly that.
            assert ly < min(fy), (
                f"the window key mark stands at gap {ly:.3f}, above the staircase's lowest "
                f"corner at {min(fy):.3f}; a reader reads it as a window the front missed")
            in_plot.append(ax.text(lx, ly, halo(BASE_NAME), ha="left", va="center",
                                   fontsize=READ, color=STRUCT["text"], zorder=5,
                                   path_effects=HALO_FX))
            in_plot.append(ax.text(lx, ly - CLOUD_LEAD, halo(FRONT_BASE_NAME), ha="left",
                                   va="center", fontsize=READ, color=STRUCT["text"],
                                   zorder=5, path_effects=HALO_FX))
            # The leader lands on the staircase's own vertical riser, above the window that
            # is its bottom corner, so it points at the line and not at a mark.
            ax.plot([lx - 0.017, fx[-1] + 0.010], [ly - CLOUD_LEAD, fy[-1] + 0.030],
                    ls="-", lw=0.5, color=GREY["mid"], zorder=1, solid_capstyle="butt")
        else:
            riser = (fx[-1], fy[-2])
            assert abs(fx[-2] - fx[-1]) < 1e-12 and fy[-2] > fy[-1], (fx, fy)

            def _off(dx, dy):
                p = ax.transData.transform(riser) + np.array([dx, dy]) * fig.dpi / 72.0
                return ax.transData.inverted().transform(p)
            for i, word in enumerate(FRONT_LABEL):
                in_plot.append(ax.annotate(
                    halo(word), riser, textcoords="offset points",
                    xytext=(FRONT_LABEL_AT[0], FRONT_LABEL_AT[1] - i * FRONT_LABEL_LEAD),
                    ha="left", va="center", fontsize=READ, color=STRUCT["text"], zorder=5,
                    path_effects=HALO_FX))
            (x0, y0), (x1, y1) = (_off(*FRONT_LEADER[0]), _off(*FRONT_LEADER[1]))
            ax.plot([x0, x1], [y0, y1], ls="-", lw=0.5, color=GREY["mid"], zorder=1,
                    solid_capstyle="butt")
    else:
        front = []

    # 2. Round 1 of each optimisation, and the hairline that joins it to its own round
    # 100.  See :data:`TRACE_LW` for the two reviews that disagree about this line and
    # for the measurement that settles it: the crossings among the five segments are
    # counted below, on the segments that were actually drawn.
    ax.plot([r["T1"] for r in mol], [r["G1"] for r in mol], marker="x", ls="none",
            ms=ROUND1_MS, mec=ROUND1_INK, mew=ROUND1_MEW, zorder=3)
    # The two populations that share this corner of the plot have to separate by ink as
    # well as by form, which is the round-24 review's first finding.  Measured on the two
    # colours actually passed to the two calls above.
    assert _grey8(ROUND1_INK) + 20 <= _grey8(GREY["mid"]), (
        f"a round-1 cross prints at grey {_grey8(ROUND1_INK)} and a natural window at "
        f"{_grey8(GREY['mid'])}; the designs' starts have to be the darker of the two")

    def _crosses(p, q):
        """Do the two open segments *p* and *q* meet anywhere but at an endpoint?"""
        def side(a, b, c):
            return ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        d1, d2 = side(*p, q[0]), side(*p, q[1])
        d3, d4 = side(*q, p[0]), side(*q, p[1])
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    # The segments are compared in PAGE coordinates, because the two axes carry different
    # quantities at different scales and a crossing is a thing a reader sees on paper.
    seg = [(r["label"],
            tuple(ax.transData.transform((r["T1"], r["G1"])) / fig.dpi),
            tuple(ax.transData.transform((r["T"], r["G"])) / fig.dpi)) for r in mol]
    def _angle(p, q):
        """The acute angle, in degrees, between two page segments."""
        u = np.array(p[1]) - np.array(p[0])
        v = np.array(q[1]) - np.array(q[0])
        c = abs(float(u @ v)) / (np.linalg.norm(u) * np.linalg.norm(v))
        return math.degrees(math.acos(min(1.0, c)))

    crossings = [(a[0], b[0], _angle((a[1], a[2]), (b[1], b[2])))
                 for i, a in enumerate(seg) for b in seg[i + 1:]
                 if _crosses((a[1], a[2]), (b[1], b[2]))]
    tangled = sorted({n for pair in crossings for n in pair[:2]})
    shallow = [c for c in crossings if c[2] < TRACE_ANGLE_MIN]
    # THE REASON NO CONNECTOR IS DRAWN, ASSERTED RATHER THAN BELIEVED.  Two reviews have
    # argued this both ways; what settles it is whether a reader could follow one line
    # through the junctions, and that is a measurement.  If a future run's molecules
    # separate -- no crossing, or none shallower than TRACE_ANGLE_MIN -- this fails and
    # the next round draws the lines.
    assert shallow, (
        f"the five chords from round 1 to round 100 no longer tangle: {crossings}.  The "
        "connectors the round-22 review asked for are now drawable; draw them")
    # Both marks of a molecule are drawn, so the thing they are the two ends of is a GAIN
    # on both axes, and that is asserted rather than described.  Where the five starts lie
    # against the window cloud is measured and printed instead of asserted: four of them
    # fall inside the cloud's own range on both axes and the fifth, C01, stands about 0.05
    # of log gap above the highest window, which is the kind of near-miss a flat "the
    # starts are inside the cloud" would have hidden.
    assert all(r["T"] > r["T1"] and r["G"] > r["G1"] for r in mol), (
        "a molecule did not improve on both axes between round 1 and round 100: "
        + str([r["id"] for r in mol if not (r["T"] > r["T1"] and r["G"] > r["G1"])]))
    starts = []
    if base:
        box = (min(b["T"] for b in base), max(b["T"] for b in base),
               min(b["G"] for b in base), max(b["G"] for b in base))
        starts = [(r["id"], box[0] <= r["T1"] <= box[1], box[2] <= r["G1"] <= box[3],
                   r["G1"] - box[3]) for r in mol]

    # 3. THE FRONT OVER EVERYTHING, which is one molecule, named on its own disc.
    #
    # It is computed here, before the discs are drawn, because the words stand on the
    # same baseline as that molecule's own name and the name has to be shifted left by
    # exactly their width.  That width is measured on the rendered glyphs below, so the
    # two strings cannot drift apart when the type changes.
    all_pts = ([(r["id"], r["T"], r["G"]) for r in mol]
               + [(b["name"], b["T"], b["G"]) for b in (base or [])])
    whole = pareto_front(all_pts)
    assert len(whole) == 1, f"the plot's own front is no longer one point: {whole}"
    top = next(r for r in mol if r["id"] == whole[0][0])
    assert top["id"] == "ISM_random_seed_42", top["id"]
    # WHAT THE LABEL ON THAT DISC CLAIMS, CHECKED POINT BY POINT.  "beats the other 24"
    # is a stronger statement than the front computed above: nondominated allows a tie on
    # one axis and the word "beats" does not.  Every other point has to be strictly under
    # BOTH axes, and the number in the string has to be how many of them there are, so a
    # future run in which something ties or overtakes this molecule fails here instead of
    # printing a false verb.
    others = [p for p in all_pts if p[0] != top["id"]]
    n_pts = len(mol) + len(base or [])
    assert len(others) == n_pts - 1, (len(others), n_pts)
    beaten = [(k, x, y) for k, x, y in others if top["T"] > x and top["G"] > y]
    assert len(beaten) == len(others), (
        f"{top['label']!r} no longer beats every other point on both axes: "
        + str([p[0] for p in others if p not in beaten]))
    # The string may not carry a bare count any more: see :data:`FRONT_NAME` for the two
    # reviews that read the old one against the axis footnote.  What is asserted is the
    # claim itself, above, and that the words still state it as a universal.
    assert "every other" in FRONT_NAME and not any(c.isdigit() for c in FRONT_NAME), (
        FRONT_NAME)
    # THE DOMINANCE SENTENCE IS NOT DRAWN ANY MORE, AND FOUR WORDS LEFT THE PANEL WITH
    # IT.  Rounds 25 to 28 set it on the top disc as "Pareto front, 1/25", then "beats the
    # other 24", then "beats every other point", and three reviews in a row said the same
    # thing about all three: it "narrates a position already visible on the axes", it
    # "restates its upper-right position".  They are right.  The disc stands alone in the
    # plot's top-right corner, above and to the right of every other mark, and that is the
    # whole claim; a reader who can see the corner does not need the sentence, and a
    # reader who cannot would not be helped by it.
    #
    # The CLAIM did not leave the build.  It is still measured point by point above --
    # strictly greater on both axes than all 24 others, so a tie fails -- and
    # :func:`main` still prints it.  What the four words paid for is the two that tell a
    # reader what the plot's two TONES mean, which three reviews have now asked for: see
    # :data:`SHOWN_KEY`.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()

    # 4. Round 100.  Fill is the off-target audit; tone is whether it reached an embryo.
    #
    # Rounds 4 to 19 spent ACCENT on this, and ACCENT is ``AGENT["aiml"]``.  The run strip
    # above now names its four sub-agents in their own agent colours, so blue says "AI/ML
    # Research Scientist" across the whole figure and may not also say "this construct is
    # photographed below" inside one panel.  What replaced it is tone, which is the cue a
    # greyscale press keeps by construction: STRUCT["text"] prints as grey 35 and
    # GREY["mid"] as grey 140, a 105-level separation against the 31 levels the accent
    # carried.  See :func:`_assert_colour_meanings`.
    for r in mol:
        ink = STRUCT["text"] if r["imaged"] else DIM
        ax.scatter([r["T"]], [r["G"]], s=ROW100_S, zorder=4,
                   facecolors=ink if r["ok"] else "none", edgecolors=ink,
                   linewidths=0.0 if r["ok"] else BASE_MEW * 2)
        dx, dy, ha, va = (AUTHOR_OFFSET.get(r["id"], LABEL_OFFSET[r["id"]])
                          if AUTHOR_LABELS else LABEL_OFFSET[r["id"]])
        # The author set every name but C01's in the plate's ink, and none in the Roman.
        name_ink = (STRUCT["text"] if r["imaged"] or (AUTHOR_LABELS and r["ok"]) else DIM)
        # The one molecule nothing dominates shares its baseline with FRONT_NAME, so its
        # own name steps left by that string's measured width plus the entry gap.
        names.append(ax.annotate(
            halo(PLOT_LABEL[r["id"]] if AUTHOR_LABELS else r["label"]), (r["T"], r["G"]),
            textcoords="offset points",
            xytext=(dx, dy), ha=ha, va=va, fontsize=READ, zorder=5,
            color=name_ink,
            fontfamily=FONT_CHAIN if (LIGHT_ONLY or not r["imaged"]) else EMPH_CHAIN,
            path_effects=HALO_FX,
            fontweight="bold" if (r["imaged"] and not LIGHT_ONLY) else "normal"))
    # Every imaged construct passes the rule, so no mark has to carry both states at once.
    assert all(r["ok"] for r in mol if r["imaged"]), [r["id"] for r in mol if r["imaged"]]

    # 4b. WHICH OF THE FIVE WERE BUILT, ON THE PLOT ITSELF.  See :data:`BUILT_MS` for the
    # author's request and for the measurement that chose this mark over a ring.  One
    # caret under each shipped molecule's disc, in that molecule's own ink, so the mark
    # says BUILT and the ink says IMAGED and neither statement is made twice.
    built = [r for r in mol if r["lead"]]
    assert len(built) == 3, [r["id"] for r in built]
    # A caret is drawn on a filled disc every time, so it never has to be read against
    # the open-disc fill rule the key states.
    assert all(r["ok"] for r in built), [r["id"] for r in built if not r["ok"]]
    drop = matplotlib.transforms.ScaledTranslation(
        0.0, -BUILT_DROP / 72.0, fig.dpi_scale_trans)
    for r in built:
        ink = STRUCT["text"] if r["imaged"] else DIM
        ax.plot([r["T"]], [r["G"]], marker="^", ms=BUILT_MS, mfc=ink, mec=ink,
                ls="none", zorder=4, transform=ax.transData + drop)
    # The caret may not land on a disc it does not point at, and it may not leave the
    # axes.  Both are measured on the page, in the same millimetres every other clearance
    # in this function is measured in.
    disc_r_mm = math.sqrt(ROW100_S / math.pi) / 72.0 / MM
    caret_mm = BUILT_MS / 72.0 / MM
    carets = [(r["label"],
               ax.transData.transform((r["T"], r["G"])) / fig.dpi
               - np.array([0.0, BUILT_DROP / 72.0])) for r in built]
    near = []
    for lab, pos in carets:
        for q in mol:
            if q["label"] == lab:
                continue
            d = math.dist(tuple(pos),
                          tuple(ax.transData.transform((q["T"], q["G"])) / fig.dpi))
            near.append((d / MM - disc_r_mm - caret_mm / 2, lab, q["label"]))
    tight = [c for c in near if c[0] < MARK_WHITE_MM]
    assert not tight, (
        "a built caret prints on a disc it does not point at: "
        + "; ".join(f"{a}'s caret is {d:.2f} mm off {b}" for d, a, b in tight))

    # 5. WHAT THE HUNDRED ROUNDS DID IS MEASURED AND PRINTED, AND NOT DRAWN.
    #
    # Rounds 23 and 24 drew the population's own displacement: a pale band from the
    # centroid of the five crosses to the centroid of the five discs, with "100 rounds"
    # along it.  The round-24 review read it as a trajectory out of the natural-window
    # cloud, which is the one reading it had to refuse, so the band is gone and the two
    # centroids are a printed measurement instead.  The gain itself is still asserted per
    # molecule, above, and the round count is on the AI/ML Scientist's card.
    s1 = (float(np.mean([r["T1"] for r in mol])), float(np.mean([r["G1"] for r in mol])))
    s2 = (float(np.mean([r["T"] for r in mol])), float(np.mean([r["G"] for r in mol])))
    assert s2[0] > s1[0] and s2[1] > s1[1], (s1, s2)
    # NOTHING IS DRAWN IN THE CORRIDOR BETWEEN THE TWO POPULATIONS, and that is now
    # asserted rather than left to the next edit's judgement: the quarter of the plot
    # between the cloud and the designs is empty because the data are, and a mark put
    # there is read as a path between them whatever it is labelled.
    corridor = [t for t in in_plot
                if s1[1] + 0.15 < t.get_position()[1] < s2[1] - 0.15]
    assert not corridor, (
        "a string stands in the corridor between the round-1 and round-100 populations: "
        + str([t.get_text() for t in corridor]))

    ax.set_xlabel(say(XLABEL), fontsize=READ, color=STRUCT["text"], labelpad=2.0)
    ax.set_ylabel(say(YLABEL), fontsize=READ, color=STRUCT["text"], labelpad=2.0)
    if AXIS_TB_ON:
        tb_art = block(fig, x_in, y_in + h_in + TB_DROP, w_in, LINE_H, z=2).text(
            0.0, 0.0, say(AXIS_TB), ha="left", va="top", fontsize=READ,
            color=STRUCT["text"])
    else:
        # With the footnote in the caption the x axis label is the plot's last line, and
        # it is what the bottom edge is measured on.
        tb_art = ax.xaxis.get_label()

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    # The tick labels are drawn by the axis and not by a say() call, which is how an
    # earlier round kept reader-visible strings out of its own word budget.
    for t in list(ax.get_xticklabels()) + list(ax.get_yticklabels()):
        say(t.get_text())
    # The definition line stands clear of the axis label above it.
    gap = (ax.xaxis.get_label().get_window_extent(rend).y0
           - tb_art.get_window_extent(rend).y1) / fig.dpi
    assert gap >= 0.3 * MM or not AXIS_TB_ON, (
        f"the B line stands {gap / MM:.2f} mm under the axis label")

    # Every drawn mark has to be separable from every other drawn mark of its own kind,
    # and every name has to keep off every mark.  Both are measured on what was placed.
    disc_mm = 2 * math.sqrt(ROW100_S / math.pi) / 72.0 / MM
    pix = [(r["label"], ax.transData.transform((r["T"], r["G"])) / fig.dpi) for r in mol]
    worst = min(((math.dist(a[1], b[1]) - disc_mm * MM) / MM, a[0], b[0])
                for i, a in enumerate(pix) for b in pix[i + 1:])
    assert worst[0] >= MARK_WHITE_MM, (
        f"{worst[1]} and {worst[2]} print {worst[0]:.2f} mm apart; the floor is "
        f"{MARK_WHITE_MM} mm")
    # HOW MUCH SHORTER THIS PLOT COULD BE, MEASURED RATHER THAN ARGUED.  Three reviews
    # have now called the white between the two populations wasted space.  It is the
    # result -- every design stands clear of every natural window on both axes at once --
    # and squeezing the y axis moves the two closest discs together, because what holds
    # them apart is mostly their 0.06 of T and only 0.02 of log gap.  The factor below is
    # the shortest this plot can be drawn before those two discs touch the white floor,
    # and :func:`main` prints it.
    pa, pb = min(((math.dist(a[1], b[1]), a, b)
                  for i, a in enumerate(pix) for b in pix[i + 1:]))[1:]
    sdx = abs(pa[1][0] - pb[1][0]) / MM
    sdy = abs(pa[1][1] - pb[1][1]) / MM
    need = (MARK_WHITE_MM + disc_mm) ** 2 - sdx ** 2
    squeeze = math.sqrt(need) / sdy if need > 0 else 0.0
    boxes = [(t.get_text(), t.get_window_extent(rend)) for t in names + in_plot]
    for i, (na, ba) in enumerate(boxes):
        for nb, bb in boxes[i + 1:]:
            assert not ba.overlaps(bb), f"{na!r} and {nb!r} overlap"
    ax_box = ax.get_window_extent(rend)
    for na, ba in boxes:
        assert ax_box.x0 - 1 <= ba.x0 and ba.x1 <= ax_box.x1 + 1, f"{na!r} leaves the axes"
        assert ax_box.y0 - 1 <= ba.y0 and ba.y1 <= ax_box.y1 + 1, f"{na!r} leaves the axes"
    # A name may not land on a mark it does not belong to.
    clear = []
    for na, ba in boxes:
        for r in mol:
            px, py = ax.transData.transform((r["T"], r["G"])) / fig.dpi
            if na in (r["label"], PLOT_LABEL[r["id"]] if AUTHOR_LABELS else None):
                continue
            d = math.dist((px, py),
                          (min(max(px, ba.x0 / fig.dpi), ba.x1 / fig.dpi),
                           min(max(py, ba.y0 / fig.dpi), ba.y1 / fig.dpi)))
            clear.append((d - disc_mm * MM / 2, na, r["label"]))
    bad = [c for c in clear if c[0] < NAME_CLEAR_MM * MM]
    assert not bad, ("a name stands on a disc it does not name: "
                     + "; ".join(f"{n!r} is {d / MM:.2f} mm off {m}" for d, n, m in bad))
    return dict(tb=tb_art, names=names, ax=ax, notes=in_plot, front=front,
                beats=len(beaten),
                squeeze=(squeeze, sdx, sdy, pa[0], pb[0]),
                gain=(s1, s2),
                whole=whole, worst=worst, disc_mm=disc_mm,
                starts=starts, crossings=crossings, tangled=tangled,
                )


#: The key over the plot: three :data:`READ` lines, and the air that keeps the last
#: line's descenders off the plot's own top.
#:
#: It has come down from five.  Round 24 moved the cloud and its own staircase out of the
#: key and onto the cloud, which is where a mark standing alone in an empty corner should
#: be named.  Round 25 moves the Pareto entry the same way and for the same reason: the
#: words now stand on the one disc they are about, so the key keeps only the marks a
#: reader meets more than once -- the two ends of an optimisation and the open disc --
#: and the one count line.
#:
#: The round-24 review asked for this twice over: "the prediction legend and microscopy
#: qualifications form dense text blocks", and "increase essential labels ... replace the
#: tiny Pareto arc with a direct annotation".  A key entry whose mark could not be drawn
#: at a readable size was paying twice: once in words and once in a mark nobody could
#: find.
#: ROUND 28 GIVES THE KEY A FOURTH LINE AND MAKES IT WRAP ITSELF.
#:
#: Three of its entries changed this round: the disc became "best of 100 rounds", the
#: cross became "after round 1", and a caret entry was added for the molecules that were
#: built.  Packed onto three fixed lines that is 63 mm of key in a 55 mm column, which the
#: build caught.  The entries are a list now and the function breaks them where they stop
#: fitting, so a key that outgrows its column costs a line instead of running off the
#: page, and the count of lines is asserted against this number.
#: FIVE AS OF ROUND 28's SECOND PASS, up from four.  The key gained the entry that states
#: what the plot's two tones mean (:data:`SHOWN_KEY`), and six entries of 12 to 45 mm do
#: not pack into four lines of a 47 mm column: the arithmetic is 193 mm of entries against
#: 188 mm of line.  It costs 2.7 mm of panel height in every layout, and it closes the
#: finding three reviews in a row have made about the dark-against-grey marks.
#: FIVE LINES, AND SIX IN THE NARROWEST OF THE THREE LAYOUTS.
#:
#: Six entries of 12 to 45 mm do not pack into four lines of a 47 mm column -- the
#: arithmetic is 193 mm of entries against 188 mm of line -- and the line that carries the
#: compound built mark takes extra air above and below it, which a narrow column pays for
#: twice because it wraps more.  v1 and v2 use four lines and two of those leads; v3's
#: 47 mm column uses five and needs the room.  The build measures what the key actually
#: used against this number rather than trusting it: see the end of :func:`draw_key`.
KEY_LINES = 2 if LEAN_KEY else (6 if VARIANT == "v3" else 5)
#: The lean key's second line opens with the compound pin, which takes COMPOUND_LEAD more.
#: It also keeps the y axis's arrowhead clear, which stands SPINE_TIP_MS / 2 above the
#: axes and under the key's second line: :func:`draw_key` asserts the white.
KEY_H = KEY_LINES * LINE_H + (0.105 if LEAN_KEY else 0.035)
#: THE KEY'S WORDS, CUT TO WHAT TELLS THE MARKS APART.  The author, 2026-11-09: "keep only
#: the bare minimum of the legends".  Each long form is kept verbatim for the caption
#: (:data:`TRACE_NAME`, :data:`OPEN_KEY`).  Two words that look cuttable are not: the
#: crosses are the state AFTER the first accepted substitution and the discs are each run's
#: BEST-SCORING iterate, both corrections of round 28, so "round 1" and "round 100" would
#: each be false.  "shown below" was wrong in this layout, where the plate stands to the
#: plot's right.  Order: the plot's own marks, then the two pins.
#: Review r1 (2026-11-09): "fails" alone, beside "built" and "shown at right", reads as an
#: experimental failure, so the ring names its rule.
KEY_WORDS = {"cross": "after round 1", "disc": ROUND100_NAME, "ring": "off-target fail",
             "built": BUILT_KEY, "shown": "shown at right"}
#: How far a compound mark sits above its own line, and the extra air the line carrying
#: one takes above and below it.  A disc with a caret touching it is 3.8 mm deep against a
#: 2.7 mm line, so a key that leads every line the same way puts the caret into the mark
#: below: see the measurement in :func:`draw_key`.
COMPOUND_RISE, COMPOUND_LEAD = 0.14, 0.045
#: How far a key entry's words stand off its own mark, and how far one entry stands off
#: the next.  The second is three times the first, so a mark binds to the words on its
#: right rather than to the entry before it.
KEY_MARK_PAD, KEY_ENTRY_PAD = 0.042, 0.125


def draw_key(fig, x_in, y_in, w_in, mol, base, n_ranked):
    """The plot's three marks, decoded above the plot, and the two counts they add up to.

    Nothing in it is typed: the three marks are drawn by the same calls
    :func:`draw_scatter` uses, and both counts are re-derived from the rows being plotted.

    The last line is the comparison the panel exists to make, which an earlier review asked
    to be made directly visible: four of the five molecules the agent designed clear the
    off-target rule and none of the twenty natural windows does.

    The duplicate-row line is gone and the word ``distinct`` stands in its place, which is
    what the round-22 review asked for.  ``ISM_random_seed_777`` is byte-identical to
    ``ISM_random_seed_42`` because the generator's seed is hardcoded, which
    :func:`load_designs` proves on every build and :func:`main` prints.

    WHAT IS LEFT IN IT IS WHAT A READER MEETS MORE THAN ONCE.  A key earns its line when
    its mark appears repeatedly in the data and cannot be labelled where it stands.  Both
    round marks qualify: five crosses and five discs, intermingled with twenty rings.  So
    does the open disc, because the fill rule it states governs twenty-six marks.  The
    two fronts and the cloud do not: each is one object in one place, and each is now
    named on the ink it names -- the cloud and its staircase since round 24,
    :data:`FRONT_NAME` since round 25.

    Two open marks stand in the plot, C01's disc and the twenty window squares, and
    round 26 separated them by FORM.  Until round 25 both were circles and only size and
    ink told them apart -- 1.9 times across, grey 110 against grey 140 -- and the review
    measured what that is worth on paper: "at print size, symbol shape does not clearly
    distinguish failure status from sequence class."  A window is a square now, so this
    key line decodes the FILL, on both classes at once, and the shape is keyed beside the
    cloud's own name.  Both measurements are still taken below, because the square still
    has to be the smaller mark.
    """
    ax = block(fig, x_in, y_in, w_in, KEY_H, z=4)
    rend = fig.canvas.get_renderer()
    arts = []
    r_in = math.sqrt(ROW100_S / math.pi) / 72.0

    # THE FOUR ENTRIES, each a mark and the words it decodes.  What is in the key is what
    # a reader meets MORE THAN ONCE and cannot be labelled where it stands: the two ends
    # of an optimisation, the fill rule that governs twenty-six marks, and the caret that
    # marks the three molecules the run built.  Neither front is in it and neither cloud:
    # each is one object in one place and each is named on the ink it names.
    #
    # Every mark is drawn by the same call :func:`draw_scatter` makes, in the dim ink,
    # because the dark cut means "this construct is on the plate below" and may not appear
    # in a key.
    def cross(x, y):
        ax.plot([x + ROUND1_MS / 144.0], [y], marker="x", ms=ROUND1_MS, mec=ROUND1_INK,
                mew=ROUND1_MEW, ls="none", clip_on=False)
        return ROUND1_MS / 72.0

    def disc(x, y):
        ax.scatter([x + r_in], [y], s=ROW100_S, facecolors=DIM, edgecolors=DIM,
                   linewidths=0.0, clip_on=False)
        return 2 * r_in

    def ring(x, y):
        ax.scatter([x + r_in], [y], s=ROW100_S, facecolors="none", edgecolors=DIM,
                   linewidths=BASE_MEW * 2, clip_on=False)
        return 2 * r_in

    def built(x, y, ink=DIM):  # noqa: F811 - the compound mark, keyed as one object
        """A disc with its caret touching it, which is the compound mark the plot draws.

        Keyed as a lone triangle in the first render, and all three reviews read the
        triangle in the DATA as a third kind of point: see :data:`BUILT_MS`.  A key that
        shows a triangle on its own is what teaches that reading, so it shows the pair.

        Drawn twice, in the plot's two tones, which is what states the tone convention:
        see :data:`SHOWN_KEY`.
        """
        ax.scatter([x + r_in], [y - COMPOUND_RISE * LINE_H], s=ROW100_S, facecolors=ink,
                   edgecolors=ink, linewidths=0.0, clip_on=False)
        ax.plot([x + r_in], [y - COMPOUND_RISE * LINE_H + BUILT_DROP / 72.0], marker="^",
                ms=BUILT_MS, mfc=ink, mec=ink, ls="none", clip_on=False)
        return 2 * r_in

    def shown(x, y):
        return built(x, y, STRUCT["text"])

    # "same 5" is the count of the rows being plotted, not a typed number.
    assert f" {len(mol)}," in TRACE_NAME, (TRACE_NAME, len(mol))
    # The order is the reading order and it also packs: the two ends of an optimisation,
    # then what was built and which of it is on the plate, then the fill rule that governs
    # every mark in the plot.  The two short entries follow the short one.
    if LEAN_KEY:
        entries = [(cross, KEY_WORDS["cross"]), (disc, KEY_WORDS["disc"]),
                   (ring, KEY_WORDS["ring"]), (built, KEY_WORDS["built"]),
                   (shown, KEY_WORDS["shown"])]
    else:
        entries = [(cross, TRACE_NAME), (disc, ROUND100_NAME), (built, BUILT_KEY),
                   (shown, SHOWN_KEY), (ring, OPEN_KEY)]

    # Laid out left to right and broken where the next entry would run off the column.
    # Each entry is measured after it is placed, because a key that is checked against a
    # typed width is a key that drifts the next time the type changes.
    # A COMPOUND MARK IS TALLER THAN A LINE, SO ITS LINE IS LED FURTHER APART.  The disc
    # and the caret under it stand 3.8 mm deep against a 2.7 mm line, and the review found
    # what that costs: "the triangle beneath the gray 'built' disc crowds the open 'fails'
    # symbol immediately below it.  At 170 mm these become an ambiguous composite glyph."
    # The line carrying them takes :data:`COMPOUND_LEAD` of extra air above and below, and
    # every gap between one line's lowest ink and the next line's highest is measured at
    # the end of this function rather than trusted to the leading.
    def extent(mark):
        """How far a mark's ink reaches above and below its own line, in inches."""
        if mark in (built, shown):
            return (COMPOUND_RISE * LINE_H + r_in,
                    -COMPOUND_RISE * LINE_H + (BUILT_DROP + BUILT_MS / 2.0) / 72.0)
        if mark in (disc, ring):
            return (r_in, r_in)
        return (ROUND1_MS / 144.0, ROUND1_MS / 144.0)

    tall = entries[0][0] in (built, shown)
    cy = LINE_H * 0.46 + (COMPOUND_LEAD if tall else 0.0)
    rows, cursor, widths = [[entries[0][0]]], 0.0, [0.0]
    ys = [cy]
    for mark, word in entries:
        mw = mark(cursor, cy)
        t = ax.text(cursor + mw + KEY_MARK_PAD, cy, say(word), ha="left", va="center",
                    fontsize=READ, color=STRUCT["text"])
        fig.canvas.draw()
        end = t.get_window_extent(rend).x1 / fig.dpi - x_in
        # The lean key breaks before the two pins, so a line holds one kind of mark: the
        # plot's own marks on the first, what was built and shown on the second.
        if (end > w_in or (LEAN_KEY and mark is built)) and cursor > 0.0:
            # It did not fit: take the whole entry down to the next line, and lead that
            # line clear of this one if either of them carries a compound mark.
            cy += (LINE_H + (COMPOUND_LEAD if tall else 0.0)
                   + (COMPOUND_LEAD if mark in (built, shown) else 0.0))
            cursor = 0.0
            tall = mark in (built, shown)
            rows.append([mark])
            ys.append(cy)
            # Take the mark down with its words.  A compound mark leaves two artists.
            for child in ([ax.collections[-1], ax.lines[-1]] if mark in (built, shown)
                          else [ax.collections[-1]] if mark in (disc, ring)
                          else [ax.lines[-1]]):
                child.remove()
            mw = mark(cursor, cy)
            t.set_position((cursor + mw + KEY_MARK_PAD, cy))
            fig.canvas.draw()
            end = t.get_window_extent(rend).x1 / fig.dpi - x_in
            widths.append(0.0)
        else:
            rows[-1].append(mark)
            tall = tall or mark in (built, shown)
        arts.append(t)
        widths[-1] = end
        cursor = end + KEY_ENTRY_PAD
    assert max(widths) <= w_in, (
        f"the mark key is {max(widths) / MM:.1f} mm on a {w_in / MM:.1f} mm column")

    # Two open marks stand in the plot -- C01's disc and the twenty window squares -- and
    # round 26 gave them two FORMS, so this line decodes the fill for both and the square
    # is keyed on the cloud it names.  Size and ink still have to agree with form: the
    # design disc prints 5.75 pt across and the window square 3.0, a factor of 1.9, and
    # the two inks are 110 against 140.  Both are measured, because a square that grew to
    # the disc's size would put the whole distinction back on four corners.
    assert BASE_MARK != "o", BASE_MARK
    ring_ratio = 2 * math.sqrt(ROW100_S / math.pi) / BASE_MS
    assert ring_ratio >= 1.8, (
        f"an open design disc is {ring_ratio:.2f} times a window square across; under "
        "1.8 the plot's two open marks stop being two marks")

    # THE LAST LINE: the comparison the panel exists to make, and the word that carries the
    # arithmetic a sixth line used to spell out.
    #
    # The ranked table holds six ROWS and this counts five MOLECULES, because
    # ``ISM_random_seed_777`` is byte-identical to ``ISM_random_seed_42``.  Round 22 spent
    # a whole line of the key on that step, ``6 ranked rows, one duplicate``, and the
    # round-22 review asked for it in the caption instead: "move duplicate-row
    # bookkeeping to the caption while retaining '4/5 distinct designs; 0/20 natural
    # windows pass'."  ``distinct`` is the review's own word and it is the one token the
    # line needs: nothing else in the panel prints the number six, so there is no longer a
    # pair of counts on the page for a reader to reconcile, and the word says a
    # de-duplication happened for a reader who goes to the table and finds six rows.
    # :func:`load_designs` still proves the duplication on every build and :func:`main`
    # still prints it, so the caption's figure stays bound to the data.
    n_pass = sum(r["ok"] for r in mol)
    n_base_pass = sum(b["ok"] for b in (base or []))
    assert 0 < n_pass < len(mol), (n_pass, len(mol))
    n_dup = n_ranked - len(mol)
    assert n_dup == len(DUPLICATE_OF) == 1, (n_ranked, len(mol))
    # Set as two fractions, which is the round-22 review's own notation for this line:
    # "retaining '4/5 distinct designs; 0/20 natural windows pass'".  It says what the
    # six words of "4 of 5 ... 0 of 20 ..." said and the two it gives back pay for the
    # round count on the plot's own gain arrow.
    # It stands on its own line under the marks, whichever line that turns out to be.
    if not LEAN_KEY:
        cy += LINE_H + (COMPOUND_LEAD if tall else 0.0)
        ys.append(cy)
        rows.append([])
        arts.append(ax.text(0.0, cy, say(
            f"{n_pass}/{len(mol)} distinct designs pass, "
            f"{n_base_pass}/{len(base or [])} windows"),
            ha="left", va="center", fontsize=READ, color=STRUCT["text"]))
    fig.canvas.draw()
    wide = max(t.get_window_extent(rend).x1 for t in arts) / fig.dpi - x_in
    assert wide <= w_in, (
        f"a key line is {wide / MM:.1f} mm on a {w_in / MM:.1f} mm column")
    # NO MARK MAY REACH THE LINE UNDER IT.  Measured between each line's lowest ink and
    # the next line's highest, which is the gap the review found closed.
    for i in range(len(rows) - 1):
        lo = max([extent(m)[1] for m in rows[i]] or [0.0])
        hi = max([extent(m)[0] for m in rows[i + 1]] or [0.0])
        gap = (ys[i + 1] - hi) - (ys[i] + lo)
        assert gap >= 0.4 * MM, (
            f"key line {i + 1} and the one under it leave {gap / MM:+.2f} mm between "
            "their marks")
    # The key was given KEY_H by the block above the plot and it has to have used no more,
    # or its last line prints over the plot's own top.
    used = ys[-1] + LINE_H * 0.54
    # The y axis's arrowhead stands above the axes at the key's left, under its last line.
    ink_bot = max(used, ys[-1] + max([extent(m)[1] for m in rows[-1]] or [0.0]))
    tip_white = KEY_H - SPINE_TIP_MS / 2.0 / 72.0 - ink_bot
    assert tip_white >= 0.4 * MM, (
        f"the key's last line stands {tip_white / MM:.2f} mm over the y axis's arrowhead")
    assert used <= KEY_H, (
        f"the key is {used / MM:.1f} mm deep and the block holds {KEY_H / MM:.1f} mm")
    return arts, wide, ring_ratio


# ----------------------------------------------------------------- the wet-lab block
#: The author's own wet-lab schematic, back on the panel.
#:
#: The author, 2026-10-24: "I kinda miss the old images for wet lab validation
#: schema/cartoon, so wonder if it would make sense to bring it back?"
#:
#: ``CARTOON_GUIDE.md`` section 3 describes the whole block, ``wetlab_block_full``:
#: heading "Wet lab validation", the reporter construct beside it, a down arrow reading
#: "create a reporter constructs / test in the lab", and the four cell types with the
#: target ringed, the three non-target blobs at reduced opacity.  The guide: "That opacity
#: contrast is the specificity claim.  Do not normalise it."
#:
#: What is placed is the two pieces of it that carry no type, and :func:`draw_wetlab` has
#: the measurement behind that choice: the whole block is 136 x 67 pt and sets its own two
#: lines at about 5 pt, so a 24 mm column would print them at about 2 pt.  Both pieces are
#: the author's own vector art, drawn whole, fitted to a box and never stretched, and
#: nothing normalises the opacity contrast.
#:
#: The block stands between the design plot and the microscopy, which is the sequence the
#: author asked for: design -> construct -> embryo.  What it adds that neither neighbour
#: carries is the object the three imaged units have in common, and the question the assay
#: asks.
#:
#: Round 18 dropped an unlabelled reporter-construct glyph because the honest caption for
#: it was not one line: the control row carries a different element and a different
#: promoter.  This block does not have that problem, because it names a METHOD and not a
#: row: it says a reporter construct was built and tested, which is true of all three
#: units, and the thing that separates the control from the designs is still printed on
#: the control's own name line in the grid.
WETLAB_CONSTRUCT = "wetlab_reporter_construct"
#: The second piece, and round 24 does not place it: see :data:`WET_CELLS_NOTE`.  It is
#: named here because the author staged it and a later round that wants it back should
#: find the file and the argument in one place.
WETLAB_CELLS = "wetlab_cell_row"
#: The lines this panel sets under the author's two pieces, in place of the author's own
#: 5 pt type.  "built" is the block's tag, and it is the word the panel may use:
#: ``08_specificity.py`` returned REFUSED on all 23 imaged series, so nothing above the
#: micrographs may say "validated".
#:
#: ROUND 22 NAMES THE THREE PARTS OF THE CONSTRUCT and drops the words "reporter
#: construct", which named the object without saying what was in it.  The round-21
#: review: "the middle 'built' column shows a reporter construct with an arrow pointing to
#: four cell cartoons, but no connector carries the selected designs into the construct or
#: the construct into the embryo images ... Label the regulatory element, promoter and
#: reporter sufficiently to explain what was built."
#:
#: The three parts are ``methods.tex``'s own: "the 200 bp element, the 129 bp mouse
#: beta-globin minimal promoter, a 6 bp leader, mNeonGreen (711 bp) and the SV40
#: polyadenylation signal".  Three of the five are drawn in the author's glyph -- the grey
#: block, the bent arrow, the red block -- and those three are the three this names.  The
#: leader and the polyadenylation signal are not drawn and are not named.
#: :func:`verify_imaging_facts` reads the order out of Methods on every build.
WET_PARTS = (f"{ELEMENT_BP} bp element", "minimal promoter", "mNeonGreen")
#: THE FOUR CELL TYPES ARE NOT IN THIS COLUMN ANY MORE, and that is round 24's change.
#:
#: The round-23 review read the chain as an experiment it is not: "the reporter construct
#: points downward to four cell cartoons, followed by 'inject into embryos' ... This can
#: read as a cell-based experimental step before injection."  It can, and nothing in the
#: run did it: there is no cell assay anywhere in this work.  The glyph was the design
#: GOAL drawn in the middle of a method, and the review's own fix -- "place the cell
#: cartoons beside that path as a labeled target specification" -- has nowhere to go in a
#: 25 mm column.
#:
#: What settles it is that the panel already draws that specification, at the head of the
#: run strip: the orchestrator's card IS ``celltype_blob_row``, the same four blobs with
#: the same target ringed, under the words "notochord, 16 hpf".  Drawn twice, the second
#: one asks a reader to find a difference between two identical pictures.  So the column
#: carries the object the author asked for -- the reporter construct -- and the chain it
#: sits in is a method from end to end: what was ordered, what it was built into, what
#: was done with it, and which photographs came out.
WET_CELLS_NOTE = ("drawn once, on the orchestrator's card, which is the same glyph with "
                  "the same target ringed")
#: The step between the plasmid and the photographs, which the column did not state.  It
#: is the author's own imperative voice, the one the whole block is written in ("create a
#: reporter constructs / test in the lab"), and it is the fact a reader would otherwise
#: get wrong: these are injected F0 mosaics, not a stable line.
WET_INJECT = "inject into embryos"
#: What was injected and what came out of it, read out of ``methods.tex`` by
#: :func:`verify_imaging_facts` on every build.
#:
#: Two words, and they are the two that keep a reader from misreading all six
#: photographs: an F0 injected animal is a MOSAIC, so a patchy reporter pattern is the
#: expected result of the method and not a weak design.  Nothing else in the panel says
#: it, and the alternative is a reader who reads patchiness as failure.
#:
#: ROUND 26 DROPS "Tol2", AND IT PAID FOR "not C01" ON THE CONTROL ROW.  The vector is
#: the one word here a reader does not need in order to read the pictures correctly: it
#: names how the transgene integrates, and what the pictures need is that it integrates
#: patchily, which "F0 mosaics" says on its own.  ``methods.tex`` carries the vector and
#: :func:`verify_imaging_facts` still asserts "Tol2" is in it on every build, so the
#: claim did not leave the record, only the plate.
WET_MOSAIC = "F0 mosaics"
#: The shipped list, which is the author's own third read-out of old panel c and was
#: missing from rounds 4 to 20.
#:
#: ``CARTOON_GUIDE.md`` section 5: old panel c runs Pareto scatter, then
#: ``shipped_list.pdf`` -- "the selection decision: which three sequences were ordered ...
#: and which one was kept as a control" -- then the micrographs.  The author's glyph is
#: not placed, for the reason every typed glyph in this figure is not placed: it sets its
#: own numbers, and they are ``log_gap 1.725``, the eps = 0 re-score that this panel's own
#: axis refuses.  What is placed is its content, at this panel's type size, in the column
#: the author asked the wet-lab block to stand in.
#:
#: It is the round-20 review's second finding: "nothing identifies the shipped set or
#: explains that C03_foxa2 was shipped but not imaged.  The central construct-to-target-
#: cell arrow does not establish which designs reached which experimental endpoint."  The
#: panel drew three photographs and five discs and never said which molecules were
#: ordered, so a reader could only guess that the three tiles were the three shipped
#: designs, which is the one reading the forensic note calls a false statement.
#:
#: Three names, in the plot's own tones: the two that reached an embryo in
#: ``STRUCT["text"]`` and the heavier cut, exactly as the plot sets them and exactly as
#: the grid sets them over the photographs, and C03 in :data:`DIM` with what happened to
#: it.  :func:`draw_shipped` reads every name from the same ``DESIGN`` entry the other two
#: places read, and asserts the set against ``load_designs``'s own three leads.
#: "not ranked" is two tokens and it is the panel's standing commitment, kept in the one
#: place the panel still prints rows in an order.  The list is grouped by what happened to
#: the molecule -- the two that reached an embryo, then the one that did not, with its
#: reason beside it -- and alphabetical inside the first group, which :func:`draw_wetlab`
#: asserts.  Without the two words a reader has a list of two names over two photographs
#: in the same order and a plot in which the second of them carries the Pareto arc, and
#: the obvious reading of the list is the one reading that is false.
#:
#: ROUND 26 PUTS THE COUNT IN FRONT OF THE WORD, AT NO WORD COST.  The round-25 review:
#: "the central 'built' list says 'shipped, not ranked' but places 'C03 not imaged'
#: beneath the two imaged designs without explicitly stating that C03 was shipped."  The
#: heading governed all three names and only two of them looked shipped, because the
#: third carried a second status beside it.  A leading count says how long the list is
#: before a reader reaches the statuses, so "not imaged" can no longer be read as "not
#: shipped either".  :func:`draw_wetlab` asserts the number against the lead set.
#:
#: "unranked" and not "not ranked", because the count has to be paid for in millimetres
#: as well as in words: "3 shipped, not ranked" measures 23.4 mm in a 22.9 mm column and
#: the build refused it.  One word says the same thing as two and gives a word back to
#: the budget.  The commitment is unchanged and it is the one this panel has kept since
#: round 20: the list is grouped by what happened to the molecule, never by score.
WET_SHIPPED = "3 shipped, unranked"
#: ROUND 28: "not imaged" WAS FALSE AND IT IS OFF THE PANEL.  A correction to the brief,
#: dated 2026-10-27 and checked against ``analysis/wetlab-validation-imaging/
#: c03-negative-result.md``: C03 was imaged in four Leica series at 2.41-2.47x, 6 to 10
#: embryos per field, every one rendered and inspected.  The result was yolk-coincident
#: fluorescence with no resolvable axial signal, and by eye it scored 12 GFP-positive of
#: 35 healthy animals, the highest rate of any design in the set.  The experiment was
#: done; only this figure leaves it out.  A panel that says an experiment was not done
#: when it was done and came out negative is making the worst statement available to it.
WET_NOT_IMAGED = "imaged, not shown"
#: The positive status, for the two names that have one.  It stands on its own line under
#: the pair rather than beside each name, because the column is 23 mm and "random start
#: 42" takes 17 of them.  "both" is the count of the pair above it and
#: :func:`draw_wetlab` asserts it against them.
#: ROUND 28, SECOND PASS, TOOK THIS LINE OFF THE PANEL.  It read "both imaged" and then
#: "both shown", and it was the positive half of a pair whose negative half now names an
#: outcome: see :func:`LIST_LINES` for what the two words paid for.  The constant is kept
#: so that a later round that wants it back finds the argument with it.
WET_IMAGED = None
#: How far the status line is indented from the names it belongs to, in inches.  It is
#: the one indent in the column and it is what makes the line a note on the pair above
#: rather than a fourth name.
WET_STATUS_INDENT = 0.052


def LIST_LINES(ship):
    """Lines in the shipped list: the header, one per name, and a status line each.

    One status line, and it is C03's.  It was beside the name until round 28's second
    pass, when it grew from "not imaged" to "not shown, negative" -- see
    :data:`WET_NOT_IMAGED` for the bench record behind both words -- and 19 mm of status
    beside a 6 mm name does not fit a 23 mm column.

    WHAT PAID FOR THE LINE WAS "both imaged", WHICH THE LIST NO LONGER NEEDS.  It was the
    positive half of a pair and it was there because the negative half said only "not
    imaged": a reader had to infer the positive from the absence of the negative.  The
    negative half now names an OUTCOME, and the two molecules it is not about are the two
    whose names head the plate's own columns, so the list states the exception and the
    plate states the rule.
    """
    return (1 + len(ship) + 1) if WET_NOTES_ON else len(ship)


# -------------------------------------------------------------------- the microscopy
#: The grid is the author's own plate: one construct per row, one channel per column.
#:
#: Rounds 4 to 17 ran it the other way, two constructs across and two channels down, and
#: showed two of the three validation results.  Both are now back as the author set them.
#: Constructs as rows is what lets a tile be 44 mm wide instead of 25: three units across
#: a 170 mm panel leaves 50 mm each for everything, two columns of tiles in a block of its
#: own leaves 44 mm for a tile alone.
#:
#: One gap between the two tiles of a construct, and a larger one between constructs.
COL_GAP = 0.090
GRID_GAP = 0.105
#: How far a name stands off the thing it names, in inches.  One distance, used for the
#: caveat over the column headings, the headings over the first name, and each construct's
#: name over its own pair of tiles.
LABEL_CLEAR = 0.066
#: One :data:`READ` line: a qualifier, a column heading, a construct's name.
NAME_H = 0.057
#: The yolk mark: an open ring, in the key beside its own sentence and on each mNeonGreen
#: tile.  On a tile it is sized from the measured inscribed radius; this is the size it
#: takes in the sentence, which is one stroked ring of the plot's own rug.
YOLK_MS, YOLK_MEW = 3.0, 0.5
#: How light a tile's own border pixels have to be before the tile gets a frame.  A merge
#: tile's 10th percentile edge runs 0.32 to 0.69 and an mNeonGreen tile's runs under 0.06,
#: so the two populations are two orders apart and the threshold is not a close call.
TILE_EDGE_DARK = 0.20
#: The air between the blocks that head the image block -- the two qualifiers, the column
#: headings, the first construct's name.  It is larger than :data:`LABEL_CLEAR`, because
#: those are different statements and the 1.5 mm a name keeps off its own tiles would set
#: them as one paragraph.
HEAD_GAP = 0.105
#: The two qualifiers over the grid: how to read the pictures, and what the largest object
#: in them is.  They are one block with its own leading, because they qualify one thing.
#: :data:`NAME_H` is the slot a single ``va="top"`` line stands in, and it is shorter than
#: the line a 7 pt face actually sets, so two lines in one block need real leading: the
#: first one is :data:`LINE_H` tall and the second stands a :data:`CAVEAT_LEAD` under it.
CAVEAT_LEAD = 0.030


def caveat_band(mode):
    """The rows-mode band over the plate's heads: the caveat line and its gap, or none."""
    return caveat_h(mode) + HEAD_GAP if MICRO_CAVEAT_ON else 0.0


def caveat_h(mode):
    """The block of qualifiers over the plate: two lines, and a third when the plate is
    turned, because the control's note has nowhere else to stand then.  See
    :func:`name_slots`."""
    return NAME_H + (LINE_H + CAVEAT_LEAD + NAME_H if mode == "cols" else 0.0)


CAVEAT_H = LINE_H + CAVEAT_LEAD + NAME_H
#: The name over a row of the plate, which round 24 sets at :data:`agstyle.BODY` and in
#: its own slot.
#:
#: The round-23 review: "Reduce annotation volume and use the recovered space to enlarge
#: essential labels and symbols."  Three strings in this panel bind a predicted molecule
#: to a photograph of a live embryo -- the row names -- and they were the same size as
#: the caveats around them.  At 8 pt they are the size of the three tags that name the
#: panel's blocks, which is the other thing a reader navigates by.
#:
#: The slot grows with the type, and that is not optional: the author's own figure
#: overlapped its row labels with its own images by about 3.2 pt, and the brief calls
#: that a reproduction defect.  A 8 pt line sets about 9.2 pt deep, so the slot is 0.075
#: in and :func:`draw_micro` measures every name against the tile under it.
ROWNAME_PT = BODY
ROWNAME_H = 0.075


#: THE OTHER WAY THE SIX TILES CAN BE SET, AND WHY ROUND 28 OFFERS IT.
#:
#: ``rows`` is the author's own plate: one construct per row, one channel per column.
#: ``cols`` turns it: one construct per COLUMN, one channel per row.
#:
#: The note at :data:`COL_GAP` records why rounds 18 to 27 ran ``rows``, and the reason it
#: gives is tile WIDTH: "Constructs as rows is what lets a tile be 44 mm wide instead of
#: 25."  The author has now asked for the opposite -- "the fish images can be a bit
#: smaller" -- and that reverses the argument, because six frames of a 1.91:1 picture set
#: three deep are what make this panel's lower half 94 mm against panel b's 49.  Turned,
#: the same six frames set two deep and the block loses about 40 per cent of its height
#: for about 20 per cent of its tile width.
#:
#: What ``rows`` still buys, and what ``cols`` costs: a row label has the block's whole
#: width to sit in, and the control's row carries the longest string on the plate.  Set as
#: a column head over a 30 mm column it has to break over two lines, which is what
#: :data:`CONTROL_NOTE_WRAP` is for.  The two layouts are offered to the author rather
#: than decided here.
#:
#: THE CHANNEL NAMES STAND OVER THEIR OWN ROW OF TILES, and the first version of this
#: layout put them in a gutter beside the tiles instead.  The gutter was measured and
#: refused: "mNeonGreen" is 16.2 mm of type at READ, so a gutter that holds it costs the
#: plate 16 mm of width, which is 5.4 mm off each of three columns.  Over the row it costs
#: 2.9 mm of height instead, and the solver then hands the plate both a wider tile and the
#: scatter a bigger square -- 32 mm and 54 mm against 29 mm and 48 mm.  Rounds 4 to 17
#: also set these in a gutter and the review measured the same thing from the other side:
#: "mNeonGreen" was 12.9 mm of type on a 13.1 mm tile.
#:
#: The two frames of one construct are stacked in one column under one name here, so the
#: heading no longer has to say they are the same field: see :data:`MICRO_HEADS_COLS`.
#: The air between a channel's name and its own row of tiles.  It is half what a name
#: keeps off the thing it names elsewhere on this panel, because the name is a single
#: short word over a row that starts immediately under it.
CHAN_CLEAR = 0.058
#: The control's note, broken where it breaks.  It is the same string
#: :data:`CONTROL_NOTE` carries and the build asserts that, so the two cannot drift and
#: the panel's word count is the same either way.
CONTROL_NOTE_WRAP = ("(unscored, not C01:", "different element, promoter)")


#: THE CONTROL'S NOTE STANDS UNDER ITS NAME AND NOT BESIDE IT, AS OF ROUND 28.
#:
#: It was beside it from round 22, and it fitted because the plate was 86 mm wide.  The
#: author asked for a narrower plate on 2026-10-27, and at 68 mm the name and the note
#: measure 68.3 mm on one line: the build failed on it rather than printing a string over
#: the margin, which is what that check is for.  The note is the one string standing
#: between a reader and the comparison ``methods.tex`` forbids, so what gives way is the
#: layout and not the words.  Every unit's name slot grows by the same line, because a
#: slot that changes depth from unit to unit sets the names on different baselines.
#: A real line of each of the two faces the plate's names use, in inches.  :data:`NAME_H`
#: and :data:`ROWNAME_H` are the slots a SINGLE ``va="top"`` line stands in and both are
#: shorter than the line their face actually sets, which is fine for one line and wrong
#: for two: the first render of the stacked note printed the control's name and its note
#: 0.5 mm apart and the descenders met.  These are what stacked lines are led by.
ROWNAME_LINE, NOTE_LINE = 0.100, LINE_H


def name_slots(mode):
    """The name slot of each unit of the plate, in the order the plate draws them.

    A column head is as deep as the deepest of the three, because three names side by side
    have to sit on one baseline.  A row name is as deep as its own unit needs, because
    three names stacked do not: only the control carries a note, and making the two
    designs pay for it would cost 4 mm of a panel the author has asked to shorten.
    """
    # THE CONTROL'S NOTE IS NOT IN THIS BAND AT ALL WHEN THE PLATE IS TURNED.  Two
    # reviews pushed it out, one from each side: broken to a column's width it cost
    # "about 10 mm above their images, leaving substantial unused space", and set as one
    # line under the three names it "extends beyond the control column into the C02
    # column, weakening the otherwise clear" binding.  Both are right, and a 52 mm string
    # has nowhere to stand in a 33 mm column.  So in ``cols`` it stands with the plate's
    # other two qualifiers, where a line that governs the whole plate belongs, and it
    # names the unit it is about: see :data:`CAVEAT_H`.  The head band is one line again
    # and the column heads sit on their own tiles.
    return [ROWNAME_LINE + (NOTE_LINE if mode == "rows" and r[0] == "control"
                            and CONTROL_NOTE_ON else 0.0)
            for r in GRID_ROWS]


#: What one construct's block costs in height: its name, the air under the name, and its
#: two tiles.
def unit_h(img_h, slot):
    return slot + LABEL_CLEAR + img_h


def row_tops(y0, img_h):
    """Where each unit of a ``rows`` plate starts, and where the last one ends.

    The three units no longer have one height, because only the control carries a note:
    see :func:`name_slots`.  Everything that has to agree with the plate's geometry --
    its own height, the bracket in :func:`main` -- reads it from here.
    """
    tops, y = [], y0
    for slot in name_slots("rows"):
        tops.append((y, slot))
        y += unit_h(img_h, slot) + GRID_GAP
    return tops, y - GRID_GAP


def micro_height(img_h, mode="rows"):
    """The whole image block, as a sum, for whichever way the plate is set.

    It is one expression so that :func:`main` and :func:`draw_micro` cannot disagree about
    the panel's own height, which is what the two columns' shared bottom line rests on.
    """
    if mode == "cols":
        # Two qualifier lines, the column heads, then two named rows of tiles.
        return ((caveat_h("cols") + HEAD_GAP) + name_slots("cols")[0] + LABEL_CLEAR
                + 2 * (NAME_H + CHAN_CLEAR + img_h) + COL_GAP)
    return (caveat_band("rows") + (NAME_H + HEAD_GAP)
            + sum(unit_h(img_h, s) for s in name_slots("rows"))
            + (len(GRID_ROWS) - 1) * GRID_GAP)


def micro_tile(w_in, aspect, mode="rows"):
    """The drawn width and height of one tile, in inches, for a block *w_in* wide."""
    if mode == "cols":
        col_w = (w_in - (len(GRID_ROWS) - 1) * COL_GAP) / len(GRID_ROWS)
    else:
        col_w = (w_in - COL_GAP) / 2
    return col_w, col_w / aspect


def micro_block_h(w_in, aspect, mode="rows"):
    """The image block's height for a block *w_in* wide, which is what :func:`main` solves."""
    return micro_height(micro_tile(w_in, aspect, mode)[1], mode)


def draw_micro(fig, x_in, y_in, w_in, frames, aspect, man, yolks, mode="rows"):
    """Three constructs, two channels each, drawn as the author's own files.

    Every one of the six images is drawn with ``imshow`` at its own pixels and its own
    values.  Nothing is inverted, stretched, gamma-corrected, recoloured or cropped, and
    :func:`_assert_as_acquired` proves each tile against the file it came from before the
    next one is drawn.

    The caveat stands above the grid and not under it, which is round 18's fix.  Three
    units of fluorescence side by side invite a comparison of brightness, the three
    acquisitions are not exposure-matched, and the sentence that says so was a footer:
    read, if at all, after the comparison had been made.

    The control is the first row, as it is in the author's plate, and its name line
    carries the one thing ``methods.tex`` insists on -- that the control and design arms
    differ in element, length and promoter, so the three rows are not one comparison.

    No crop.  The round-17 review allowed a larger notochord crop for the fluorescence row
    if the intensity mapping were untouched and the box marked on the merge, and this
    build measured the box before drawing it.  One box common to all three frames keeps 42
    per cent of the control's bright pixels, 42 per cent of C02's and 76 per cent of random
    start 42's, because the three embryos differ in posture: the control and C02 express
    along a dorsal line and down the ventral trunk, random start 42 in a scattered band
    across the middle of its frame.  A box that keeps three quarters of one unit's signal
    and two fifths of another's is a selection that falls differently on the three units
    being compared, and a box per unit is a selection on the quantity under test.  The
    legibility the crop was asked for is bought by the block's own size instead: a tile is
    about 44 x 23 mm here against 25 x 13 mm in round 17, which is three times the area.
    :func:`main` prints the measured crop fractions on every build so the refusal stays a
    measurement.
    """
    col_w, img_h = micro_tile(w_in, aspect, mode)
    tiles, green, shown, names, heads, merge_tiles = [], [], [], [], [], []
    gutters = []
    framed, yolk_art = [], []
    area = col_w * img_h / MM ** 2               # drawn area of one tile, mm^2

    # The two qualifiers, first ink of the block, over everything they qualify.  The first
    # says how to read the pictures and the second says what the largest object in them is.
    if MICRO_CAVEAT_ON or mode == "cols":
        cap = block(fig, x_in, y_in, w_in, caveat_h(mode))
        caveat = cap.text(0.0, 0.0, say(MICRO_CAVEAT), ha="left", va="top",
                          fontsize=READ, color=STRUCT["text"])
    # NO YOLK LINE AND NO RING IN THIS BLOCK.  Both keyed a sentence that is no longer
    # printed: see :data:`MICRO_YOLK`.  The ring itself is still drawn on every
    # mNeonGreen tile, where it marks what was measured.
    assert MICRO_YOLK is None, MICRO_YOLK
    caveat_art = [caveat] if (MICRO_CAVEAT_ON or mode == "cols") else []
    if mode == "cols":
        # The control's note, as the plate's third qualifier.  It names the unit it is
        # about, because a line that runs the block's whole width cannot be read as the
        # first column's label: see :func:`name_slots` for the two reviews that moved it.
        caveat_art.append(cap.text(
            0.0, LINE_H + CAVEAT_LEAD, say(f"{CONTROL_ROW_NAME} {CONTROL_NOTE}"),
            ha="left", va="top", fontsize=READ, color=STRUCT["text"]))

    def place(i, j, png, label, tx, ty):
        """Draw one of the six frames at *tx*, *ty*, and record everything about it.

        It is one function because the two plate layouts differ only in WHERE a tile goes:
        every check on the pixels, the yolk ring, the frame rule and the bookkeeping that
        the asserts at the end of this function read are the same in both.
        """
        g = frames[png][0]
        lo, hi = _assert_as_acquired(g, png, frames)
        ax = ax_at(fig, tx, ty, col_w, img_h)
        tiles.append((col_w, img_h, frames[png][1]["width_px"],
                      frames[png][1]["height_px"]))
        # No cmap, no vmin, no vmax, no norm: an RGB array in [0, 1] is drawn by
        # matplotlib exactly as it stands, and any of those four would be a display
        # mapping on real experimental data.
        ax.imshow(g, aspect="auto", interpolation="lanczos")
        shown.append((("merge", "mNeonGreen")[j], label, lo, hi,
                      float(g[..., 1].mean()), float(np.percentile(g[..., 1], 99.5))))
        if j == 1:
            green.append((label, float(np.percentile(g[..., 1], 99.5))))
            # The yolk, marked where it was measured.  It is drawn on the mNeonGreen
            # tile and not on the merge, because the merge carries the brightfield and
            # a reader can see the yolk in it; this is the tile where the anatomy is
            # invisible and the diffuse green is the thing being misread.
            x_px, y_px, r_px = yolks[i][1:4]
            # Dashed, and that is what keeps a 10 mm circle on a black field from
            # reading as an object in the specimen.  At 0.30 of the radius the mark
            # was a dot and a solid stroke was right for it; at 0.95 it is the second
            # brightest thing in the frame unless it is broken, and the frame's
            # subject is what glows.  A dash also says "drawn here", which is true:
            # it is the inscribed circle, not a traced yolk boundary.
            rr = YOLK_RING_FRAC * r_px
            th = np.linspace(0, 2 * np.pi, 361)
            if YOLK_RING_ON:
                ax.plot(x_px + rr * np.cos(th), y_px + rr * np.sin(th), ls=(0, (4, 3)),
                        lw=YOLK_MEW, color=GREY["rule"], zorder=5)
            # Inside the ring, which is the one place on this tile the word can stand
            # without pointing at something: the interior is measured dark and
            # measured clean of bright signal, so no puncta lie under it and none lie
            # between it and the ring it names.  Outside, at 0.95 of the inscribed
            # radius, the word would hang off the left edge of the tile.
            #
            # THE WORD STANDS IN THE FIRST RING ONLY, AND THE RING IS WHAT CARRIES IT
            # DOWN THE OTHER TWO ROWS.  Round 22 put it in all three, against the
            # round-21 finding that an unlabelled circle "can still be read as a
            # highlighted reporter-positive region".  The round-24 review found the
            # cost of that: "'Yolk' is repeated inside all three fluorescence images
            # ... use one shared yolk key with consistent dashed outlines."
            #
            # Both are satisfiable at once because the key above the grid already
            # draws this exact ring beside the sentence that explains it, at the same
            # dash and the same stroke, and the first photograph under that key
            # carries the word inside the ring.  A reader meets the mark three times
            # and the word twice before the second ring, which is what a key is for.
            # The two words this gives back pay for the seed genes on the biologist's
            # card.
            # NO WORD INSIDE THE RING.  The author took the label off the panel
            # altogether; see :data:`MICRO_YOLK`.  The ring is the whole mark now and
            # the caption carries what it is.
        if j == 0:
            merge_tiles.append((label, ax, g))
        ax.set_xticks([])
        ax.set_yticks([])
        # A frame only where the tile has no edge of its own.  Round 18 framed all six
        # at one weight, and the review asked for the ones that add nothing to go: an
        # mNeonGreen tile is near-black to its own corners and is its own boundary,
        # while a merge tile is a light grey field that runs into the paper.  Which is
        # which is measured on the author's own border pixels rather than assumed.
        edge = np.concatenate([g[0].ravel(), g[-1].ravel(),
                               g[:, 0].ravel(), g[:, -1].ravel()])
        light = float(np.percentile(edge, 10)) >= TILE_EDGE_DARK
        framed.append((label, ("merge", "mNeonGreen")[j], light,
                       float(np.percentile(edge, 10))))
        for sp in ax.spines.values():
            sp.set_visible(light)
            sp.set_linewidth(0.4)
            sp.set_color(GREY["rule"])

    def construct_name(ax_blk, did, x, y, wrap):
        """Set one construct's name, and the control's note with it.

        The two designs take the heavier cut, which is the join to their own discs in the
        plot; the control takes neither, because it is not a design and has no disc there.
        Its note is the one string standing between a reader and the comparison
        ``methods.tex`` forbids, so it is set in the body's own grey 35 and not as an
        aside.
        """
        if did != "control":
            names.append(ax_blk.text(x, y, say(DESIGN[did][0]), ha="left", va="top",
                                     fontsize=ROWNAME_PT, color=STRUCT["text"],
                                     fontfamily=FONT_CHAIN if LIGHT_ONLY else EMPH_CHAIN,
                                     fontweight="normal" if LIGHT_ONLY else "bold"))
            return
        # Grey 35, as of round 23.  Round 22 set the name at grey 110 and the qualifier
        # beside it at 118; darkening the qualifier to the body's ink left a row whose
        # caveat printed darker than its own name.  The control is still told from the two
        # designs by the cut, which is the plot's own cue: it takes neither the heavier
        # face nor the bold weight.
        names.append(ax_blk.text(x, y, say(CONTROL_ROW_NAME), ha="left", va="top",
                                 fontsize=ROWNAME_PT, color=STRUCT["text"]))
        # The note stands UNDER the name in both layouts, and a column head takes it in
        # two lines where a row name takes it in one.  Same words either way: the build
        # asserts the two halves against :data:`CONTROL_NOTE`.  See :func:`name_slot` for
        # what moved it off the name's own line.
        if wrap or not CONTROL_NOTE_ON:
            # The plate is turned, and the note stands with the plate's other two
            # qualifiers rather than under this column's name: see :func:`name_slots`.
            return
        names.append(ax_blk.text(x, y + ROWNAME_LINE, say(CONTROL_NOTE), ha="left",
                                 va="top", fontsize=READ, color=STRUCT["text"]))

    if mode == "cols":
        # ONE CONSTRUCT PER COLUMN, ONE CHANNEL PER ROW.  See :data:`CHAN_CLEAR` for why
        # round 28 offers this and what it costs.  The control is still the first unit,
        # which is the author's own plate order read off the manifest; here that puts it
        # in the leftmost column rather than the top row.
        head_y = y_in + caveat_h(mode) + HEAD_GAP
        hb = block(fig, x_in, head_y, w_in, name_slots("cols")[0])
        for i, row in enumerate(GRID_ROWS):
            construct_name(hb, row[0], i * (col_w + COL_GAP), 0.0, True)
        rows_top = head_y + name_slots("cols")[0] + LABEL_CLEAR
        unit_row = NAME_H + CHAN_CLEAR + img_h + COL_GAP
        for j, word in enumerate(MICRO_HEADS_COLS):
            ry = rows_top + j * unit_row
            hb2 = block(fig, x_in, ry, w_in, NAME_H)
            heads.append(hb2.text(0.0, 0.0, say(word), ha="left", va="top",
                                  fontsize=READ, color=STRUCT["text"]))
            ty = ry + NAME_H + CHAN_CLEAR
            gutters.append((heads[-1], ty))
            for i, row in enumerate(GRID_ROWS):
                did = row[0]
                label = CONTROL_ROW_NAME if did == "control" else DESIGN[did][0]
                place(i, j, row[1 + j], label, x_in + i * (col_w + COL_GAP), ty)
        # Every column head keeps its own gutter over the first row it names, which is the
        # same measurement the row names take in the other layout.
        for t in names:
            gutters.append((t, rows_top))
    else:
        # One heading per channel, over its own column, horizontal.  Rounds 4 to 17 set
        # these rotated in a gutter beside the tiles, where "mNeonGreen" was 12.9 mm of
        # type on a 13.1 mm tile and the review found the panel's essential text small and
        # pale.  A column has a head; a row has a name.
        head_y = y_in + caveat_band(mode)
        hb = block(fig, x_in, head_y, w_in, NAME_H)
        for j, word in enumerate(MICRO_HEADS if MICRO_CAVEAT_ON else MICRO_HEADS_COLS):
            heads.append(hb.text(j * (col_w + COL_GAP), 0.0, say(word), ha="left",
                                 va="top", fontsize=READ, color=STRUCT["text"]))

        row_y = head_y + NAME_H + HEAD_GAP
        tops, _ = row_tops(row_y, img_h)
        for i, (did, merge_png, sig_png) in enumerate(GRID_ROWS):
            top, slot = tops[i]
            nb = block(fig, x_in, top, w_in, slot)
            construct_name(nb, did, 0.0, 0.0, False)
            tile_y = top + slot + LABEL_CLEAR
            gutters.append((names[-1], tile_y))
            label = CONTROL_ROW_NAME if did == "control" else DESIGN[did][0]
            for j, png in enumerate((merge_png, sig_png)):
                place(i, j, png, label, x_in + j * (col_w + COL_GAP), tile_y)

    # EVERY ROW NAME KEEPS ITS OWN GUTTER, measured on the placed string.  The author's
    # own figure overlapped its row labels with its own images by about 3.2 pt, because
    # the gaps were 3.4 pt and the labels about 7 pt tall, and the brief calls that a
    # reproduction defect.  The names are 8 pt here, so the measurement matters more than
    # it did and is taken on the rendered text rather than on the slot it was given.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    page_h = fig.get_size_inches()[1]
    clear = [(t.get_text(), t.get_window_extent(rend).y0 / fig.dpi - (page_h - ty))
             for t, ty in gutters]
    assert all(c > 0 for _, c in clear), (
        "a row name prints over its own tiles: "
        + ", ".join(f"{n!r} {c / MM:+.2f} mm" for n, c in clear))

    # The frame goes on every merge tile and on no mNeonGreen tile, and that is a
    # measurement of the author's own frames and not a rule typed here.
    assert [f[1] for f in framed if f[2]] == ["merge"] * len(GRID_ROWS), framed
    # The frame must hold on an uncoated press.
    assert _grey8(GREY["rule"]) <= 0.83 * 255, (
        f"the tile frame prints as grey {_grey8(GREY['rule'])}, under a 17% step from paper")
    # One printed width and one printed height for every tile.  It is what makes the scale
    # bar a length for all six, so it is asserted and not assumed.
    assert len({(round(w, 9), round(h, 9)) for w, h, _, _ in tiles}) == 1, tiles
    assert len(tiles) == 2 * len(GRID_ROWS), tiles
    asp = [w_px / h_px for _, _, w_px, h_px in tiles]
    assert max(asp) / min(asp) - 1 <= 0.01, (
        f"the six frames differ in aspect by {(max(asp) / min(asp) - 1):.2%}; one printed "
        "width is no longer one magnification")
    # The three mNeonGreen tiles keep their real difference in signal, which is the whole
    # reason no per-tile stretch is applied.  The manifest records the spread this would
    # erase: 0.871 for the control against 0.310 and 0.137 for the two designs.
    ratio = max(v for _, v in green) / min(v for _, v in green)
    assert ratio > 3.0, (
        f"the three mNeonGreen tiles now differ by only {ratio:.2f}x at the 99.5th "
        "percentile of green; something is normalising them")

    bar = scalebar(fig, merge_tiles, col_w, man)
    grid_h = micro_height(img_h, mode)
    return (shown, green, ratio, caveat_art, bar, names, heads, area, asp,
            grid_h, img_h, col_w, framed, yolk_art)



#: Where the bar stands inside the tile it is drawn on, as a margin in millimetres from
#: that tile's right and bottom edges, and the air the label takes above it.  The whole
#: object has to fall in empty field, and :func:`scalebar` measures that field on the
#: author's own pixels rather than trusting these numbers.
BAR_INSET_MM, BAR_LABEL_MM = 2.0, 2.8
#: The darkest pixel the bar's own patch of tile may hold, as the smallest of the three
#: channels.  The C02 merge frame's empty field sits at about 0.70 and its embryo runs well
#: below 0.50, so a floor of 0.60 separates "field" from "specimen" with room to spare.
#: It is lower than round 16's 0.72 because round 16 re-mapped the row onto a field level
#: it chose; this is the author's own field, at whatever level the author's rig recorded.
BAR_FIELD_FLOOR = 0.60
#: The window a bar may print in, as a fraction of the drawn tile.  The ceiling came down
#: from 0.32 when the tile grew to 44 mm: at 0.32 the 500 um bar printed 11.2 mm of heavy
#: black rule across a photograph, which is a bar competing with its own picture.  At 0.20
#: the chosen length is 250 um on a 5.6 mm rule.
#: The ceiling went back up in round 19 because the type did.  A "500 um" label at
#: :data:`READ` measures 8.2 mm, so the 250 um bar it would otherwise stand over -- 5.2 mm
#: on a 41 mm tile -- would be overhung by 58 per cent and read as a number floating over a
#: dash.  The 500 um bar is 0.255 of the tile, the label sits inside it, and the overhang
#: check below is the one that decides rather than this range.
SCALEBAR_SPAN = (0.12, 0.26)


def plate_scale(man):
    """Pixels per micrometre, re-derived from the author's own bar on every build.

    The bar in the author's figure is a stroked line on the page, not ink in any image, so
    its length is in page points and the images' scale is in pixels per point.  Both are
    read out of the source PDF and the manifest and multiplied:

        px per um = (bar length in pt) * (frame px / frame pt) / (the bar's own number)

    Round 16 hard-coded ``(191 / 744) * 747 / 500``, measured once by eye off a 300 dpi
    render of a *different* PDF.  Nothing in the build could tell whether it still
    described the images being drawn.  What is read here instead is the author's own bar:
    its length, its label and the placement of the tile it is drawn over, so a re-exported
    figure moves the panel's bar with it or fails the build.

    The two inputs are independent -- the bar comes from the PDF's drawing operators and
    the frame size from the manifest's own placement record -- and the function asserts
    they agree about the page before it multiplies them.
    """
    import re
    import fitz
    # Opened from the pinned bytes and never from a path: see :func:`source_pdf`.
    doc = fitz.open(stream=source_pdf(man, "the micrograph manifest"), filetype="pdf")
    page = doc[0]
    labels = [(s["text"], s["bbox"]) for b in page.get_text("dict")["blocks"]
              for l in b.get("lines", []) for s in l["spans"]
              if re.search(r"\d+\s*[µμ]m", s["text"])]
    assert len(labels) == 1, (
        f"the provenance root carries {len(labels)} scale-bar labels, not one: blob "
        f"{man.get('source_pdf_blob', '?')[:12]} of "
        f"{os.path.basename(man.get('source_pdf_repo', '?'))}\n  This panel re-derives "
        "the author's own bar "
        "from their own figure, so the bar has to be TEXT in it.  Two things make this "
        "fail and they need opposite fixes.  If the file is a composed figure, it is the "
        "wrong file and the root must be repointed.  If it is a later export of the "
        "author's figure in which the label was flattened into an image, then it is the "
        "wrong VINTAGE: the panel's micrographs were cut from the one that still carries "
        f"the label as text.  Labels found: {labels}")
    text, lbox = labels[0]
    um = float(re.search(r"(\d+)\s*[µμ]m", text).group(1))
    # The bar is the horizontal stroke under its own label.  Nothing else in the figure is
    # a zero-height stroke within a line of that text, and the build fails if that stops
    # being true rather than picking the first match.
    bars = [d["rect"] for d in page.get_drawings()
            if d["type"] == "s" and d["rect"].height < 0.5
            and d["rect"].width > 2.0
            and abs(d["rect"].y0 - 0.5 * (lbox[1] + lbox[3])) < 12.0
            and d["rect"].x0 > lbox[0] - 30.0 and d["rect"].x1 < lbox[2] + 30.0]
    assert len(bars) == 1, f"found {len(bars)} candidate scale bars beside {text!r}: {bars}"
    bar_pt = bars[0].width
    # The frame the bar is drawn over, from the manifest's own placement record.
    over = [m for m in man["images"].values()
            if m["placement_in_source_pt"]["x0"] - 1 <= bars[0].x0
            and bars[0].x1 <= m["placement_in_source_pt"]["x1"] + 1
            and m["placement_in_source_pt"]["y_top"] - 1 <= bars[0].y0
            <= m["placement_in_source_pt"]["y_bottom"] + 1]
    assert len(over) == 1, (
        f"the bar lies over {len(over)} frames in the pinned provenance root.  The "
        "author's own "
        "plate places one 500 um bar over one frame; if this file has been replaced -- a "
        "composed figure installed over the path, say -- then it is not the plate this "
        "panel's micrographs were cut from and its bar is not theirs")
    place = over[0]["placement_in_source_pt"]
    px_per_pt = over[0]["width_px"] / place["width_pt"]
    # The second view of the same quantity: every frame in the author's grid is placed at
    # one scale, so every one of them has to return this same pixels-per-point.
    others = [m["width_px"] / m["placement_in_source_pt"]["width_pt"]
              for m in man["images"].values()]
    assert max(others) / min(others) - 1 < 0.01, (
        f"the author's frames are placed at {min(others):.2f} to {max(others):.2f} px per "
        "pt; one bar is not a length for all of them")
    px_per_um = bar_pt * px_per_pt / um
    doc.close()
    return px_per_um, um, bar_pt, px_per_pt


def scalebar(fig, merge_tiles, col_w, man):
    """One bar at the plate's own scale, in the empty field of a merge tile.

    Which merge tile is a measurement and not a choice: the function walks the three in
    the order the grid draws them and takes the first whose lower-right corner holds no
    pixel darker than :data:`BAR_FIELD_FLOOR`.  Round 17 drew the bar on the first merge
    tile and asserted the field afterwards, so a new first row -- which is what adding the
    control did -- would have failed the build rather than moved the bar.

    The bar is a physical length, so it keeps its pixel count whatever the tile; only its
    fraction of the tile changes.  Rather than assert that fraction, the length is chosen:
    the longest round value that prints inside :data:`SCALEBAR_SPAN`.

    Which tile, and why that one.  Rounds 4 to 11 put the bar inside the left *mNeonGreen*
    tile, when that tile was inverted and black was signal: it was then the densest black
    object in the picture, lying where a reader looks for expression.  As acquired the
    mNeonGreen tile is near-black everywhere, so a black bar would be invisible in it and a
    white one would be the brightest object in a frame whose subject is what glows.  The
    merge tile is a light grey field with dark anatomy on it, so a black bar there is
    unambiguous and lands on neither reading.

    It stands in the lower-right corner of the left merge tile, and the patch of the
    author's own pixels it and its label cover is measured before either is drawn: no pixel
    under them may be darker than :data:`BAR_FIELD_FLOOR` in any channel.  That check is
    what keeps a future pair of frames from putting the bar over an embryo.

    One bar for the whole grid.  All six images are the author's own frames of one size,
    drawn at one width, which :func:`draw_micro` asserts, so the six stand at one
    magnification and this bar is a length for each of them.
    """
    px_per_um, src_um, bar_pt, px_per_pt = plate_scale(man)
    h, w = merge_tiles[0][2].shape[:2]
    fits = [(u, u * px_per_um) for u in SCALEBAR_CHOICES
            if SCALEBAR_SPAN[0] <= u * px_per_um / w <= SCALEBAR_SPAN[1]]
    assert fits, (f"no round bar length prints inside {SCALEBAR_SPAN} on a {w} px tile at "
                  f"{px_per_um:.4f} px per um")
    um, bar_px_w = fits[0]
    frac = bar_px_w / w                      # the bar as a fraction of the drawn tile
    bar_in = frac * col_w
    px_mm = w / (col_w / MM)                 # tile pixels per printed millimetre
    inset = BAR_INSET_MM * px_mm
    x1, x0 = w - inset, w - inset - bar_px_w
    y1 = h - inset
    # The patch the bar and its label cover, with half a millimetre of margin around it,
    # measured on each candidate tile in the order the grid draws them.
    pad = 0.5 * px_mm
    fields = []
    for label, cand_ax, tile in merge_tiles:
        patch = tile[int(y1 - (BAR_LABEL_MM + 0.5) * px_mm - pad):int(y1 + pad),
                     int(x0 - pad):int(min(w, x1 + pad))]
        fields.append((label, float(patch.min())))
    # Every candidate is measured before one is picked, and that is round 19's change.
    # The review asked for "calibrated scale bars for each specimen row".  The answer is a
    # measurement rather than a decision: no corner of the random start 42 merge frame
    # holds empty field -- the embryo's tail reaches the lower right and the field itself
    # runs dark -- so a bar per row would put a black rule on a specimen in one row of
    # three.  What the panel does instead is state the thing the three rows share, beside
    # the tag that names the block: all six tiles are the author's own frames of one pixel
    # size drawn at one width, which :func:`draw_micro` asserts, so this bar is a length
    # for every one of them.
    ok = [(k, v) for k, v in fields if v >= BAR_FIELD_FLOOR]
    assert ok, ("no merge tile has empty field under the bar: "
                + ", ".join(f"{k} {v:.3f}" for k, v in fields)
                + f" (floor {BAR_FIELD_FLOOR})")
    home, worst = ok[0]
    ax = next(a for lab, a, _ in merge_tiles if lab == home)
    ax.plot([x0, x1], [y1, y1], lw=1.0, color=STRUCT["text"], solid_capstyle="butt",
            zorder=5, clip_on=False)
    # 6 pt, the panel's own type size.  R8 allows 5 pt for a unit, and at 5 pt this label
    # was the only sub-6 pt string on the page and its smallest mark, on a grey field.
    t = ax.text(0.5 * (x0 + x1), y1 - 0.45 * px_mm, say(f"{um} µm"), ha="center",
                va="bottom", fontsize=READ, color=STRUCT["text"], zorder=5)
    box = t.get_window_extent(fig.canvas.get_renderer())
    tall, wide = box.height / fig.dpi, box.width / fig.dpi
    assert tall / MM <= BAR_LABEL_MM, (
        f"the scale-bar label is {tall / MM:.2f} mm and the field measured for it is "
        f"{BAR_LABEL_MM} mm")
    # The number may overhang the bar a little, but not so far that it reads as a figure
    # floating over a dash rather than as that bar's length.
    #
    # Strict containment (wide <= bar_in) was the earlier rule and it cannot be met here.
    # The bar's printed length is set by the plate, not by a free parameter: the author's
    # own 500 um bar spans 191 of 744 px, so 500 um is 25.5% of a 25 mm tile, or 6.38 mm,
    # while "500 um" at the 6 pt type floor measures 6.88 mm. No choice in SCALEBAR_CHOICES
    # and no value of SCALEBAR_SPAN changes that, because neither moves the plate scale.
    #
    # An 8% overhang is ordinary in published microscopy and reads correctly. The case the
    # strict rule was written against was 250 um at 5 pt, where a 5.51 mm label stood over
    # a 3.81 mm bar and overhung it by 45% on both sides. So the rule is a bound on the
    # ratio, not containment, and the real constraint on where the bar may sit is
    # BAR_FIELD_FLOOR, which measures empty field on the author's own pixels.
    # Round 19: the label fits INSIDE the bar, so the rule is containment again.
    #
    # ROUND 28 RE-POINTS IT TO 8 PER CENT, AND THE CAUSE IS THE AUTHOR'S INSTRUCTION AND
    # NOT THIS CHECK.  The bar's printed length is the plate's own: 500 um is 25.5% of a
    # frame, so a 30 mm tile prints it at 7.65 mm and "500 um" at READ measures 7.98 mm.
    # No entry in SCALEBAR_CHOICES is longer than 500 um and nothing in SCALEBAR_SPAN
    # moves the plate scale, so containment is unreachable the moment a tile goes under
    # about 31 mm, which is what "the fish images can be a bit smaller" asked for on
    # 2026-10-27.  Eight per cent is 0.09 mm of label hanging over each end of the bar,
    # which is a hairline; the case the rule was written against was a 5.51 mm label over
    # a 3.81 mm bar, 45 per cent on each side, and that still fails here.
    BAR_LABEL_OVERHANG = 1.08
    assert wide <= BAR_LABEL_OVERHANG * bar_in, (
        f"the scale-bar label is {wide / MM:.2f} mm over a bar of {bar_in / MM:.2f} mm, "
        f"an overhang of {wide / bar_in - 1:.0%} against a {BAR_LABEL_OVERHANG - 1:.0%} cap")
    return (frac, tall, um, bar_in, worst, wide, px_per_um, src_um, bar_pt,
            px_per_pt, home, fields)



#: No arrow joins the tags.  Round 8 drew two, each 13 mm and each anchored to the tag it
#: arrived at, and the second one ran from x 100 to 113 mm at 1.4 mm above "round 100",
#: overlapping that string by 9 mm.  At print size the two set as one unit, "round 100 -->
#: imaged in embryos", and the arrow's tail started 0.7 mm from an accent disc, so three
#: accent designs appeared to have gone into embryos.  Two did.
#:
#: Anchoring to the tag each arrow leaves moves the same collision onto "round 1", because
#: the header line runs the width of the plot and the tag row is 0.7 mm above it.  Raising
#: the arrows to the panel letter's baseline detaches them from the type they belong to.
#: What the arrows encoded was order, and three tags left-aligned on the three blocks they
#: name, read left to right, already carry it.  By R7 they are erased, and the band between
#: the tag row and the header line is opened instead.


def _assert_colour_meanings(fig, mol):
    """Require every coloured string on the finished panel to say one thing, and say it once.

    One colour, one meaning is a claim about the whole panel rather than about the block
    being written, so it is checked once on the finished figure.

    What changed in round 20, and why.  The author asked for the four sub-agents to be
    named on the run strip with their own icons and the figure's own agent colours, "so a
    reader carries the mapping down the figure".  ``ACCENT`` is ``AGENT["aiml"]``: the same
    ink.  Rounds 4 to 19 spent that ink inside this panel on "the run shipped this design"
    and then on "this construct reached an embryo", so taking the author's request would
    have printed blue beside a role name and blue beside a construct name on one page.

    The accent is therefore gone from this panel and the hue budget belongs to the four
    roles.  What marks the two constructs that reached an embryo is tone and weight:
    ``STRUCT["text"]`` against ``GREY["mid"]``, which is a 105-level separation in the grey
    a press holds, against the 31 levels the accent carried.  The join between the plot and
    the photographs is unchanged and is the strongest cue of the three: the same construct
    name, read from one ``DESIGN`` entry, printed beside a disc and again over a photograph.

    Three things are required here, and the first two are new:

    1. The three non-black agent inks appear on exactly one string each, and that string is
       that role's own name on the run strip.
    2. No string anywhere on the panel is ``ACCENT``.
    3. The heavier cut names exactly the two imaged constructs, twice each.
    """
    import matplotlib.colors as mcolors
    strings = [t for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip()]

    def at(colour):
        want = mcolors.to_rgba(colour)
        return sorted(t.get_text() for t in strings
                      if mcolors.to_rgba(t.get_color()) == want)

    # 1. One agent ink, one role name, once.  The orchestrator's ink is pure black and is
    # not separable by hue from any other black on the page, so it is excluded by name
    # rather than silently passed: what is asserted for it is that its ink IS black.
    assert AGENT_INK["orchestrator"] == AGENT["orchestrator"] == "#000000", AGENT_INK
    role_strings = {LABEL[k] for k, _, _ in RUN}
    assert len(role_strings) == len(RUN), role_strings
    drawn = {t.get_text() for t in strings}
    assert role_strings <= drawn, (
        f"a sub-agent is not named on the strip: {sorted(role_strings - drawn)}")
    role_hits = {}
    for key in ("biologist", "aiml", "comp"):
        hit = at(AGENT_INK[key])
        want = [s for s in hit if s == LABEL[key]]
        assert hit == want and len(hit) == 1, (
            f"{AGENT_INK[key]} is the {LABEL[key]}'s ink and it also says: "
            f"{[s for s in hit if s not in want]}")
        role_hits[key] = hit[0]
    # The orchestrator's ink is black and cannot be told from the body text by hue, so what
    # is asserted for it is the other two cues its three siblings carry: the heavier cut,
    # and its own face beside it, which :func:`draw_run_strip` asserts.
    orc = [t for t in strings if t.get_text() == LABEL["orchestrator"]]
    assert len(orc) == 1 and list(orc[0].get_fontfamily())[:1] == (
        FONT_CHAIN if LIGHT_ONLY else EMPH_CHAIN)[:1], orc
    role_hits["orchestrator"] = orc[0].get_text()
    # 2. The accent is AGENT["aiml"] and says nothing in this panel at all.
    stray = at(ACCENT)
    assert not stray, (
        f"ACCENT is AGENT['aiml'] and now says {stray} as well as naming a sub-agent")
    # 3. The heavier cut marks the two constructs that reached an embryo, in both places
    # they are named: beside their own disc in the plot, and over their own photographs.
    # The panel letter is excluded: every panel letter in the figure is set in the heavier
    # cut, which is a fact about the figure's typography and not about a construct.
    # Three places each now, and the third is the shipped list: a construct that reached
    # an embryo is named beside its own disc, in the list of what was ordered, and over
    # its own photographs.  The count is exact in both directions, so a bold string
    # anywhere else on the panel fails the build.
    imaged = sorted(DESIGN[i][0] for i, _, _ in IMAGED)
    heavy = sorted(t.get_text() for t in strings
                   if t.get_text().strip() != PANEL_LETTER
                   and list(t.get_fontfamily())[:1] == EMPH_CHAIN[:1]
                   and t.get_text() not in role_strings)
    assert heavy == ([] if LIGHT_ONLY else sorted(imaged * 3)), (
        f"the heavier cut also says: {heavy}")
    # The panel letter is agstyle's and the author sets the letters in the composite.
    bold = [t.get_text() for t in strings if t.get_fontweight() in ("bold", 700)
            and t.get_text().strip() != PANEL_LETTER]
    assert not (LIGHT_ONLY and bold), f"the author set the panel in Light; bold: {bold}"
    # The tone that replaced the accent has to beat the tone it replaced, or the swap cost
    # the panel a cue.  ACCENT prints as grey 109 against the dim side at 110: 1 level.
    # The pair measured is the pair DRAWN -- :data:`DIM` against ``STRUCT["text"]`` -- so
    # a future round that re-tones either side is measured here and not described here.
    gap = _grey8(DIM) - _grey8(STRUCT["text"])
    assert gap > abs(_grey8(ACCENT) - _grey8(GREY["mid"])), (
        f"an imaged name prints {gap} grey levels off a name that was not imaged, which is "
        f"no better than the {abs(_grey8(ACCENT) - _grey8(GREY['mid']))} the accent gave")
    return role_hits, heavy, gap


def measure_weight(fig, png_path, names, mol):
    """Prove from the rendered pixels that an imaged row label prints heavier.

    A declared weight is not a printed one: ``fontweight="bold"`` is a no-op when no bold
    cut of the family is installed, which is the case for Avenir here, so the weight comes
    from :data:`agstyle.EMPH_CHAIN` and has to be measured.  This reads the figure back,
    converts it to the grey a press would hold, and takes each row label's ink per unit of
    its own bounding box.

    The two rows whose constructs reached an embryo must out-print the three that did
    not, which is the panel's drawn reason for a row order that is not the axis's and the
    cue a greyscale press keeps when the accent flattens.
    """
    import matplotlib.image as mpi
    page = mpi.imread(png_path)[..., :3]
    lin = np.where(page <= 0.04045, page / 12.92, ((page + 0.055) / 1.055) ** 2.4)
    y = lin @ np.array([0.2126, 0.7152, 0.0722])
    grey = np.where(y > 0.0031308, 1.055 * y ** (1 / 2.4) - 0.055, 12.92 * y)
    s = page.shape[1] / (fig.get_figwidth() * fig.dpi)
    rend = fig.canvas.get_renderer()
    out = {}
    for t, r in zip(names, mol):
        e = t.get_window_extent(rend)
        box = grey[int((page.shape[0] / s - e.y1) * s):int((page.shape[0] / s - e.y0) * s),
                   int(e.x0 * s):int(e.x1 * s)]
        out[r["label"]] = (float((box < 0.75).mean()), r["imaged"])
    shot = [v for v, seen in out.values() if seen]
    rest = [v for v, seen in out.values() if not seen]
    assert min(shot) > max(rest), f"the imaged rows do not print heavier: {out}"
    return out, min(shot) / max(rest)


# ------------------------------------------------------------------- the wet-lab column
#: The drawn width of the reporter construct, as a fraction of the wet-lab column.  The
#: construct is 45.7 x 10.8 pt and the cell row is 104.5 x 29.0 pt, so drawing both to the
#: column's full width would make a 200 bp element wider than four cells.
CONSTRUCT_FRAC = 0.82
#: How long the author's "feeds into" arrow is drawn when it is turned to point down, and
#: the white above and below it.
#:
#: The author's arrow is 6.3 x 2.0 pt and it keeps that aspect, so its length sets its
#: WEIGHT.  The first round-20 render drew it 16 mm long to fill the column, which made it
#: 5 mm wide: a black wedge that was the heaviest object in the panel and read as a
#: statement rather than as a step.  Never stretch art, and never enlarge a glyph past the
#: weight it was drawn at either; the column's white is cheaper than a blot.
#:
#: What the column's white is.  The three columns under the run strip share a top line and
#: a bottom line, and the image block sets that height: 87 mm for three constructs at two
#: channels each.  The wet-lab stack is 26 of those 87.  It is top-aligned, so the "built"
#: tag stands on its own block's first ink the way the other two tags do, and the rest of
#: the column is the gutter between the design plot and the plate.
#: The lean column (2026-11-09) gives the two arrows 1.1 mm less each, and a little over.  The plate lost its
#: caveat and the control's note, so the bracket the chain ends on rose 6.8 mm, and without
#: this the chain met it by shrinking the author's embryos from 11.6 to 9.5 mm.
WET_ARROW_H = 0.19 if WET_NOTES_ON else 0.145
WET_AIR = 0.062
#: The height the injection drawing is given in the vertical chain, and in the horizontal
#: band.  See :data:`EMBRYO_STAGES` for whose art it is and which stages are placed.
#: Both are boxes, not scales: the drawing fits a circle to the shorter side of the box it
#: is handed and the needle takes the rest, so neither number stretches anything.
#: The stage row's height is its width's, because the stages are fitted to the column and
#: set at one height: see :func:`embryo_h`.  What is declared here is only the CEILING the
#: band version may take, since a band hands the row a height as well as a width.
WET_INJECT_BAND_H = 0.52
#: The bracket in the gutter that holds the two rows the shipped constructs produced:
#: how far its stem stands off the left edge of the image block, how far its two arms
#: reach back under the photographs, the width the author's arrow is drawn at in what is
#: left of the gutter, and the stem's weight.
#:
#: The arms point INTO the image block rather than away from it, so the mark closes on
#: the thing it holds.  They are shorter than the stem is long by a factor of twenty,
#: which is what keeps a bracket from reading as a frame.
#: ROUND 24's SECOND RENDER MOVED THE STEM LEFT AND SHORTENED THE ARMS.  The first put
#: the stem 0.76 mm off the image block and gave the arms 0.97 mm, so each arm ended 0.2
#: mm INSIDE the first tile's column and the top one ran under the row name it was
#: pointing at.  A bracket that touches what it holds reads as a frame.  The arms now
#: stop 0.6 mm short of the block.
BRACKET_INSET, BRACKET_ARM, BRACKET_ARROW_W, BRACKET_LW = 0.054, 0.030, 0.082, 0.6
#: Where the author's own construct glyph puts its element block, as a fraction of the
#: glyph's width, and where it puts its reporter block.  The arrow from the shipped list
#: lands on the middle of the first, and the two swatches that key the parts list are
#: sampled from the middle of each.  :func:`sample_construct` measures both on the pixels
#: and fails the build if what it finds there is not a grey block and a red one.
ELEM_SPAN, REPORTER_SPAN = (0.02, 0.46), (0.54, 0.98)
#: The height in the glyph at which both blocks are sampled, as a fraction from the top.
#: The author's bent promoter arrow stands over the gap between the two blocks and takes
#: the upper half of the page box, so the blocks are the lower two thirds of it.
PART_SAMPLE_Y = 0.78
#: The size of a part's own mark in the list under the construct, in inches: a swatch of
#: the colour the author drew that part in, or the promoter's bent arrow.
PART_MARK_W, PART_MARK_H = 0.062, 0.019


def sample_construct(a):
    """The two block colours of the author's construct glyph, measured on its pixels.

    Returns one entry per part of :data:`WET_PARTS`, in the order the glyph draws them:
    the element block's colour, ``None`` for the minimal promoter, which is a line and not
    a block, and the reporter block's colour.  The two samples are what the swatches in
    the parts list are drawn in, so the list is keyed to the art by measurement and cannot
    drift from it when the glyph is re-cut.
    """
    h, w = a.shape[:2]
    row = int(PART_SAMPLE_Y * h)
    out = []
    for lo, hi in (ELEM_SPAN, REPORTER_SPAN):
        patch = a[row - 2:row + 3, int(lo * w):int(hi * w)]
        med = np.median(patch.reshape(-1, 3), axis=0)
        assert med.max() < 0.93, (
            f"the construct glyph has no block at {lo:.2f}-{hi:.2f} of its width: the "
            f"pixels there are {med.round(3)}, which is paper")
        out.append(tuple(float(v) for v in med))
    grey, rep_block = out
    # The element block is grey and the reporter block is the reporter's own green, as of
    # round 28: the author authorised recolouring their red block so that one reporter is
    # one colour across the construct, the cartoons and the photographs.  If a re-cut
    # swaps the two blocks, the swatches would key the wrong parts silently.
    import colorsys
    assert max(grey) - min(grey) < 0.06, f"the element block is not grey: {grey}"
    assert rep_block[1] - max(rep_block[0], rep_block[2]) > 0.20, (
        f"the reporter block is not green: {rep_block}")
    want = colorsys.rgb_to_hsv(*matplotlib.colors.to_rgb(REPORTER_GREEN))[0] * 360.0
    got = colorsys.rgb_to_hsv(*rep_block)[0] * 360.0
    assert abs(got - want) <= 2.0, (
        f"the reporter block sits at hue {got:.1f} and the reporter's green at "
        f"{want:.1f}; the swatch and the art have drifted apart")
    return [grey, None, rep_block]


#: THE INJECTION STEP, AND IT IS THE AUTHOR'S OWN ART AFTER ALL.
#:
#: The author, 2026-10-27: "the injection schematic is in the original Figure 1, where we
#: show the zebrafish embryo, injecting plasmids, etc., using glyphs."  An earlier pass of
#: this round drew a needle at a one-cell embryo from primitives, because the wet-lab
#: block of ``Fig_agent_architecture.pdf`` has no such drawing.  It is in the author's
#: CONCEPT cartoon instead, and the six developmental stages are cut from there: see
#: :data:`CONCEPT_MANIFEST`.  The drawn glyph is gone and nothing on this panel is
#: agent-made art any more.
#:
#: WHICH STAGES, AND WHY TWO.  The column is 24 mm and the full six-stage series does not
#: fit it; a shorter series is a crop and never a squeeze.  Stage 1 is a blastula with one
#: cell picked out, which is the stage a plasmid is injected at, and stage 6 is the
#: elongated larva carrying a full dorsal stripe, which is the stage the micrographs
#: beside it were taken at.  The pair says "it goes in early, it shows up late", which is
#: the one thing the step has to say.
#:
#: WHAT IS NOT PLACED, AND WHY.  ``embryo_series_full`` carries the signal key inside it
#: and that key is 138 px wide, so the whole piece drops under 300 ppi past 0.46 in.  The
#: stages are placed individually instead; each has 1.8 in or more of headroom.  The key
#: itself is not placed: it decodes a blue intensity ramp that this panel does not ask a
#: reader to read.
#:
#: WHAT IS NOT DUPLICATED.  The column already draws the author's reporter construct, and
#: the concept cartoon's own step begins with a construct bar of its own.  Two construct
#: glyphs in one column would be two drawings of one object, so what is placed is the
#: EMBRYOS alone and the construct stays the one the column already had.
#:
#: THE COLOUR IS THE AUTHOR'S AND IS NOT CHANGED HERE.  The reporter domain in these
#: embryos is blue; the micrographs under them are green, and blue elsewhere in this
#: figure names the AI/ML Scientist.  Reused art keeps the author's colours, so the risk
#: is reported and not edited away.
EMBRYO_STAGES = ("embryo_stage_1", "embryo_stage_6")
#: The white between two stages of the series, in inches.
EMBRYO_GAP = 0.055


def embryo_aspects():
    """The width-to-height ratio of each placed stage, from the author's own page boxes."""
    return [w / h for _, w, h in (load_cartoon(n) for n in EMBRYO_STAGES)]


def embryo_h(w_in):
    """How tall the stage row stands when it is fitted to a box *w_in* wide.

    The stages are set at ONE height, which is how the author draws the series, so the
    row's height falls out of its width and is not a free parameter.
    """
    span = w_in - EMBRYO_GAP * (len(EMBRYO_STAGES) - 1)
    return span / sum(embryo_aspects())


#: The least depth the stage row may be given, in inches.  Below this the larva stops
#: being a fish and the step stops being readable, so a layout that squeezes it fails the
#: build instead of printing a smear.
EMBRYO_FLOOR = 0.30


def embryo_row_w(h):
    """How wide the stage row stands at height *h*."""
    return h * sum(embryo_aspects()) + EMBRYO_GAP * (len(EMBRYO_STAGES) - 1)


def draw_embryos(fig, x_in, y_in, w_in, h_in):
    """Place the author's stages side by side, fitted to the box and never stretched.

    The row is centred in its box, because a row set at less than the box's full width
    left-aligned reads as a row that ran out rather than as a step.

    Returns the drawn size of each stage in millimetres and its effective resolution,
    which :func:`main` prints and the provenance record names.
    """
    asp = embryo_aspects()
    h = min(h_in, embryo_h(w_in))
    assert h >= EMBRYO_FLOOR, (
        f"the stage row is {h / MM:.1f} mm deep against a {EMBRYO_FLOOR / MM:.1f} mm "
        "floor; the chain has no room for the step the author asked for")
    out, x = [], x_in + (w_in - embryo_row_w(h)) / 2.0
    for name, a in zip(EMBRYO_STAGES, asp):
        wi, hi, ppi = draw_cartoon(fig, name, x, y_in, h * a, h)
        # BioRender art is an embedded raster with a soft mask, so each glyph has a
        # printed width past which it drops under 300 ppi.  The manifest records it and
        # the build refuses to draw past it rather than printing a soft picture.
        import json
        g = json.load(open(CONCEPT_MANIFEST, encoding="utf-8"))["glyphs"][name]
        assert wi <= g["max_width_in_at_300ppi"] + 1e-9, (
            f"{name} is drawn {wi:.2f} in wide against a {g['max_width_in_at_300ppi']} in "
            "ceiling at 300 ppi")
        out.append((name, wi * 25.4, hi * 25.4, ppi))
        x += h * a + EMBRYO_GAP
    assert x - EMBRYO_GAP <= x_in + w_in + 1e-6, (x, x_in + w_in)
    return out


def draw_wetlab(fig, x_in, y_in, w_in, h_in, mol, gutter, bracket):
    """The shipped designs, the construct they became, and the two rows they produced.

    The author asked for this block back: "I kinda miss the old images for wet lab
    validation schema/cartoon, so wonder if it would make sense to bring it back?"  It
    stands between the design plot and the microscopy, which is the sequence the author
    named: design -> construct -> embryo.  What it carries that neither neighbour does is
    the object in between, a reporter plasmid, and what was done with it.

    ROUND 24 MAKES THE CHAIN A METHOD FROM END TO END.  Round 22 built it as a chain and
    the round-23 review found two things wrong with where it ends: the four cell types
    stood between the construct and the injection, where they "can read as a cell-based
    experimental step before injection", and the arrow out of the column "ends in the
    space between microscopy rows ... it does not identify which images resulted from the
    shipped designs."  Both are closed.  The cell row is gone, for the reason recorded at
    :data:`WET_CELLS_NOTE`: it is the design goal, it is already drawn on the
    orchestrator's card at the head of the panel, and in the middle of a method it reads
    as an experiment nobody ran.  And the arrow now lands on a BRACKET that holds the two
    rows the shipped constructs produced, and no other row:

        shipped C02 v2 / random start 42 / C03 not imaged
            |  the author's arrow, landing on the ELEMENT block of the construct
        the construct, with its three parts named and keyed to the art's own colours
        inject into embryos
            ->  the author's arrow, in the gutter, into a bracket that spans the C02 v2
                and random start 42 rows; the control row stands above its top arm

    The control is the row the bracket excludes, which is the one thing the panel may not
    leave implicit: ``tbxta`` was imaged and never shipped.  Its own name line already
    says it is a different element and a different promoter; the bracket says the same
    thing a second way, by not reaching it.

    The author's whole block, ``wetlab_block_full``, is 136 x 67 pt and sets its own two
    lines at about 5 pt.  Drawn in a 25 mm column that type falls to about 2 pt, and drawn
    large enough to keep it the block would take 48 mm of a 170 mm panel.  So the piece of
    it that carries no type is placed instead -- ``wetlab_reporter_construct``, the
    author's own vector art, unmodified -- and the lines are set here at :data:`READ`.
    The author's own "feeds into" arrow joins the parts, turned to point down, which is
    the same mark the run strip uses between its cards.

    Nothing here claims a result: ``08_specificity.py`` returned REFUSED on all 23 imaged
    series, no specificity number exists, and the block is tagged "built" rather than
    "validated".
    """
    arts = []
    cw = w_in * CONSTRUCT_FRAC
    ca, cpw, cph = load_cartoon(WETLAB_CONSTRUCT)
    ch = cw * cph / cpw
    ship = [r for r in mol if r["lead"]]

    def sum_to(air, e_h, upto=3):
        """The stack's height, in inches, with *air* in each of its three air gaps.

        *upto* is how much of the chain to measure: 3 is the whole stack, and 2 stops at
        the middle of the line that names the injection, which is where the arrow out of
        this column stands.
        """
        h = LIST_LINES(ship) * LINE_H + air + WET_ARROW_H + air
        if upto < 1:
            return h
        h += ch + LABEL_CLEAR + len(WET_PARTS) * LINE_H + air
        if upto < 2:
            return h
        # The arrow onto the injection, then the drawing and the air under it.  The
        # drawing is measured in LABEL_CLEAR and not in *air*, because it is a picture
        # with its own caption under it and the distance between those two is the distance
        # every other name keeps off the thing it names on this panel.
        #
        # THE ARROW IS ROUND 28'S SECOND PASS.  The first render had the construct, then
        # the drawing, with nothing between them, and the review found it: "the central
        # reporter construct and needle-at-embryo drawing have no connecting arrow ... text
        # carries the construct-to-injection transition."  The band already drew one there
        # and the column did not, so the two chains said the same thing two ways.
        h += WET_ARROW_H + air + e_h + LABEL_CLEAR
        return h + (LINE_H * 0.45 if upto == 2 else (2 if WET_NOTES_ON else 1) * LINE_H)

    # THE CHAIN'S LAST LINE IS ALIGNED WITH THE TOP ARM OF THE BRACKET, so the arrow that
    # leaves this column starts on the words that name the step and ends where the two
    # rows it points at begin.  The slack between the chain's natural height and that
    # line is divided equally among the chain's air gaps rather than dropped into one, so
    # the chain stays evenly spaced.  How many gaps there are is read off :func:`sum_to`,
    # which is linear in the air, rather than counted by hand: counting it by hand is
    # what put the first version of this 2.0 mm out.
    #
    # Round 23 aimed at the white BETWEEN the two rows, which is 26 mm further down, and
    # the review read the arrow as landing on nothing: "the final arrow ends in the space
    # between microscopy rows."  Aimed at the bracket's top arm the chain needs 2.3 mm of
    # air in each gap instead of 9.5, so the column reads as a chain rather than as four
    # objects at the four corners of a hole.
    # ROUND 28 AIMS AT THE MIDDLE OF THE BRACKET AND NOT AT ITS TOP ARM.  Two things
    # changed under this line at once: the plate lost height, because the author asked for
    # smaller tiles, and the chain gained the injection drawing, because the author asked
    # for the step back.  The top arm is 35 mm below the column's first ink in this
    # layout and the chain needs 51, so the old aim point fails the build rather than
    # crowding quietly, which is what it is for.
    #
    # The middle of the stem is the right place to land anyway.  What the round-23 review
    # objected to was an arrow that "ends in the space between microscopy rows" and
    # therefore named no set; an arrow that lands on the bracket's own stem names the set
    # the bracket holds, and the arm it points between is not the statement.
    arrow_y = 0.5 * (bracket[0] + bracket[1])
    # HOW TALL THE STAGE ROW MAY BE.  It wants the column's full width, which sets its
    # height; where the chain cannot reach the bracket at that height the row gives the
    # difference back, because the row is the one element of the chain whose size is a
    # box and not a line of type.  :func:`draw_embryos` refuses to go under its floor.
    e_h = embryo_h(w_in)
    short = (arrow_y - y_in) - sum_to(WET_AIR, e_h, 2)
    if short < 0:
        e_h += short
    extra = (arrow_y - y_in) - sum_to(WET_AIR, e_h, 2)
    n_air = sum_to(1.0, e_h, 2) - sum_to(0.0, e_h, 2)
    assert extra >= -1e-9, (   # e_h is solved to meet the arm, to rounding
        f"the wet-lab chain is {-extra / MM:.1f} mm too tall to reach the bracket's top "
        "arm; shorten the chain or move the bracket")
    air = WET_AIR + extra / n_air
    stack = sum_to(air, e_h)
    assert stack <= h_in, (
        f"the wet-lab column needs {stack / MM:.1f} mm and has {h_in / MM:.1f} mm")
    # Top-aligned, so the "built" tag over the column stands on its own block's first ink
    # the way the other two tags do.  Round 20's first render centred the stack and put
    # 32 mm of white between the tag and the thing it names.
    top = y_in
    rend = fig.canvas.get_renderer()

    # 1. THE SHIPPED LIST, FIRST.  It stood under the cell row through round 21 and the
    # review found the column's chain broken at both ends: "no connector carries the
    # selected designs into the construct".  The three molecules that were ordered are now
    # the first thing in the column, directly under the plot's own three names and
    # directly above the construct they were built into, with the author's arrow pointing
    # from them into the element block of that construct.
    #
    # The imaged set is not the shipped set: C03 was ordered and never imaged, and the
    # control was imaged and never ordered.  Each name is read from the same ``DESIGN``
    # entry the plot and the grid read, in the plot's own two tones, so the three places
    # cannot drift apart.
    lst = block(fig, x_in, top, w_in, LIST_LINES(ship) * LINE_H, z=2)
    # The header takes the muted ink the column's other label takes, so the lines under
    # it read as the list and not as a further entry of it.
    if WET_NOTES_ON:
        arts.append(lst.text(0.0, 0.0, say(WET_SHIPPED), ha="left", va="top", fontsize=READ,
                             color=GREY["text"]))
    # EVERY NAME IN THE LIST CARRIES ITS IMAGING STATUS AS OF ROUND 26.  The round-25
    # review asked for "an explicit shipped set ... with imaging status beside each", and
    # two of the three names had none: C03 said "not imaged" and the other two said
    # nothing, so a reader had to infer the positive from the absence of the negative.
    # The status for the two that were imaged is one line under the pair, because
    # "random start 42" and a status word do not fit side by side in a 23 mm column:
    # the name alone measures 17 mm of it.  :data:`WET_IMAGED` says "both", which is the
    # count of the pair it stands under and is asserted against it.
    line = 1 if WET_NOTES_ON else 0
    for i, r in enumerate(ship):
        t = lst.text(0.0, line * LINE_H, say(r["label"]), ha="left", va="top",
                     fontsize=READ,
                     color=STRUCT["text"] if r["imaged"] else DIM,
                     fontfamily=FONT_CHAIN if (LIGHT_ONLY or not r["imaged"]) else EMPH_CHAIN,
                     fontweight="bold" if (r["imaged"] and not LIGHT_ONLY) else "normal")
        arts.append(t)
        line += 1
        if not r["imaged"] and WET_NOTES_ON:
            # Grey 35, not grey 118: this is the string that keeps the panel from
            # implying the three photographs are the three shipped designs, and as of
            # round 28 it also carries what the imaging of this one found.  It stands on
            # its own indented line, as the pair's status does, because it no longer fits
            # beside the name.
            arts.append(lst.text(WET_STATUS_INDENT, line * LINE_H, say(WET_NOT_IMAGED),
                                 ha="left", va="top", fontsize=READ,
                                 color=STRUCT["text"]))
            line += 1
    assert line == LIST_LINES(ship), (line, LIST_LINES(ship))
    y = top + LIST_LINES(ship) * LINE_H + air

    # 2. The author's own arrow, turned to point down, standing over the ELEMENT block of
    # the construct rather than over the middle of the column.  Where it lands is the
    # statement: a shipped molecule is the 200 bp element and nothing else in the plasmid.
    # Turning is not redrawing and not stretching: the glyph keeps its own aspect, and the
    # box is what changes.
    aw = WET_ARROW_H * 2.03 / 6.29
    aa, apw, aph = load_cartoon(ARROW_CARTOON)
    elem_mid = x_in + ELEM_SPAN[0] * cw + (ELEM_SPAN[1] - ELEM_SPAN[0]) * cw / 2.0
    ax_ar = ax_at(fig, elem_mid - aw / 2.0, y, aw, WET_ARROW_H)
    show_art(fig, ax_ar, np.rot90(aa, 3), aw, WET_ARROW_H, ARROW_CARTOON)
    ax_ar.set_zorder(2)
    y += WET_ARROW_H + air

    # 3. The construct, and its three parts named under it.  Each part's mark is sampled
    # from the author's own art at build time -- the grey of the element block, the red of
    # the reporter block -- so the key cannot drift from the picture it keys, and the
    # promoter's mark is the bent arrow the author drew, at this column's own ink.
    cwi, chi, cppi = draw_cartoon(fig, WETLAB_CONSTRUCT, x_in, y, cw, ch)
    y += ch + LABEL_CLEAR
    swatch = sample_construct(ca)
    pb = block(fig, x_in, y, w_in, len(WET_PARTS) * LINE_H, z=2)
    for i, (word, mark) in enumerate(zip(WET_PARTS, swatch)):
        cyi = (i + 0.42) * LINE_H
        if mark is None:
            # The minimal promoter, drawn as the author draws it: up, then right, with a
            # head.  It is a primitive of the author's own glyph recomposed at the size of
            # a line of type, in the ink this column's words take.
            pb.plot([PART_MARK_W * 0.18, PART_MARK_W * 0.18, PART_MARK_W * 0.78],
                    [cyi + PART_MARK_H, cyi - PART_MARK_H, cyi - PART_MARK_H],
                    ls="-", lw=0.7, color=STRUCT["text"], solid_capstyle="butt",
                    clip_on=False)
            pb.plot([PART_MARK_W * 0.92], [cyi - PART_MARK_H], marker=">", ms=2.4,
                    color=STRUCT["text"], clip_on=False)
        else:
            pb.add_patch(matplotlib.patches.Rectangle(
                (0.0, cyi - PART_MARK_H), PART_MARK_W, 2 * PART_MARK_H,
                facecolor=mark, edgecolor="none", clip_on=False))
        arts.append(pb.text(PART_MARK_W + KEY_MARK_PAD, cyi, say(word), ha="left",
                            va="center", fontsize=READ, color=STRUCT["text"]))
    y += len(WET_PARTS) * LINE_H + air

    # 3b. THE ARROW ONTO THE EMBRYOS, then the author's own stage series.  The author
    # asked for the step back on 2026-10-27 and the column had only ever stated it in
    # words.  :data:`EMBRYO_STAGES` carries whose art it is, which two stages are placed
    # and what is deliberately left out of the series.
    #
    # The arrow stands over the FIRST stage, which is the one the plasmid goes into.  Its
    # predecessor stood over the element block of the construct, 8 mm to the left of what
    # it was pointing at, and the review found it: "the middle-column arrow below the
    # reporter ends in whitespace above and left of the injection drawing."
    first_mid = (x_in + (w_in - embryo_row_w(e_h)) / 2.0
                 + e_h * embryo_aspects()[0] / 2.0)
    ax_ar2 = ax_at(fig, first_mid - aw / 2.0, y, aw, WET_ARROW_H)
    show_art(fig, ax_ar2, np.rot90(aa, 3), aw, WET_ARROW_H, ARROW_CARTOON)
    ax_ar2.set_zorder(2)
    y += WET_ARROW_H + air
    embryo_art = draw_embryos(fig, x_in, y, w_in, e_h)
    y += e_h + LABEL_CLEAR

    # 4. What was done with the plasmid, under the picture of it being done.  One line,
    # and the chain's last.
    blk2 = block(fig, x_in, y, w_in, 2 * LINE_H, z=2)
    arts.append(blk2.text(0.0, 0.0, say(WET_INJECT), ha="left", va="top", fontsize=READ,
                          color=STRUCT["text"]))
    # What the animals are, under the step that made them: see :data:`WET_MOSAIC`.
    if WET_NOTES_ON:
        arts.append(blk2.text(0.0, LINE_H, say(WET_MOSAIC), ha="left", va="top",
                              fontsize=READ, color=GREY["text"]))
    # 5. THE STEP INTO THE PHOTOGRAPHS: the author's arrow in the gutter, into a bracket
    # that holds the two rows the shipped constructs produced.
    #
    # The arrow alone was round 22's answer and the round-23 review measured what it
    # reached: "the final arrow ends in the space between microscopy rows ... it does not
    # identify which images resulted from the shipped designs."  An arrow points at a
    # place; a bracket names a SET, and the set is the thing that had to be said, because
    # the first row of the plate is a control that was never shipped.  The bracket's top
    # arm is the line the arrow arrives on and its bottom arm is the last tile of the
    # second design, so the two arms are exactly the two rows and the control stands
    # above the whole mark.
    ah = ARROW_W * 2.03 / 6.29
    inject_mid = y + LINE_H * 0.45
    assert abs(inject_mid - arrow_y) < 0.2 * MM, (
        f"the chain's last line is {(inject_mid - arrow_y) / MM:+.2f} mm off the "
        "bracket's top arm; the arrow would point at nothing")
    stem_x = x_in + w_in + gutter - BRACKET_INSET
    ax_ar3 = ax_at(fig, stem_x - BRACKET_ARROW_W, inject_mid - ah / 2.0,
                   BRACKET_ARROW_W, ah)
    show_art(fig, ax_ar3, aa, BRACKET_ARROW_W, ah, ARROW_CARTOON)
    ax_ar3.set_zorder(2)
    # The bracket itself, drawn in the gutter in the body's own ink: a stem down the two
    # rows and an arm into the page at each end.  It is a primitive and not one of the
    # author's glyphs, and it takes the ink of the column it belongs to.
    H_fig = fig.get_size_inches()[1]
    gax = fig.add_axes([0.0, 0.0, 1.0, 1.0], zorder=2)
    gax.set_xlim(0, fig.get_size_inches()[0])
    gax.set_ylim(H_fig, 0)
    gax.set_axis_off()
    gax.patch.set_alpha(0.0)
    gax.plot([stem_x, stem_x], [bracket[0], bracket[1]], ls="-", lw=BRACKET_LW,
             color=STRUCT["text"], solid_capstyle="butt", clip_on=False)
    for yy in bracket:
        gax.plot([stem_x, stem_x + BRACKET_ARM], [yy, yy], ls="-", lw=BRACKET_LW,
                 color=STRUCT["text"], solid_capstyle="butt", clip_on=False)
    # The list is the run's three shipped designs and nothing else, the two that reach a
    # photograph are the two the grid draws, and the order is the panel's own: grouped by
    # what happened to the molecule and alphabetical inside a group, which is
    # :func:`row_order`.  It is not the author's list order, which is by log gap; a ranked
    # list of three would put "random start 42" first and say with its position the one
    # thing the panel has spent six rounds refusing to say.
    assert len(ship) == 3 and sum(r["imaged"] for r in ship) == len(IMAGED), ship
    # The count the heading prints is the length of the list under it.
    assert WET_SHIPPED.split()[0] == str(len(ship)), (WET_SHIPPED, len(ship))
    assert [r["imaged"] for r in ship] == [True, True, False], ship
    assert [r["label"] for r in ship[:2]] == sorted(r["label"] for r in ship[:2]), ship
    assert {r["id"] for r in ship if not r["imaged"]} == {"ISM_NOTO16_C03_foxa2"}, ship

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    over = [t.get_text() for t in arts
            if t.get_window_extent(rend).x1 / fig.dpi > x_in + w_in + 1e-6]
    assert not over, f"a wet-lab line runs past its column: {over}"
    # The bracket holds the two rows that carry a shipped construct and nothing else, and
    # the control row is above its top arm.  Both are measured by :func:`main` against
    # the grid's own geometry, which is where the two numbers come from.
    return (arts, [(WETLAB_CONSTRUCT, cwi * 25.4, chi * 25.4, cppi)], stack,
            (stem_x, bracket), embryo_art)


#: The horizontal chain's fixed widths, in inches: the shipped list, the construct with
#: its parts named under it, and the injection with its own two lines under it.  Each is
#: a BOX, and every glyph inside one is fitted to its box and never stretched.  The air
#: between them is what is left of the band, divided equally, so the chain stays evenly
#: spaced whatever width :func:`main` hands it.
WET_BAND_W = (0.92, 1.05, 0.95)
#: What the band keeps under the chain for the arrow that drops into the plate.
WET_BAND_DROP = 0.155
#: The least depth the band may be given when it stands over the plate, and the depth it
#: takes when it stands across the whole page.  The first is a floor the width solver
#: works against; the second is a choice, and the height it costs is v3's whole price.
WET_BAND_MIN_H, WET_BAND_FULL_H = 0.80, 0.80
#: The furthest apart the horizontal chain's four gaps may be set.  Past this the chain
#: stops reading as a chain and becomes five objects in a row, so the slack goes into an
#: elbow into the bracket instead: see :func:`draw_wetlab_band`.
WET_BAND_AIR_MAX = 0.26


def draw_wetlab_band(fig, x_in, y_in, w_in, h_in, mol, bracket):
    """The same chain as :func:`draw_wetlab`, laid out left to right instead of down.

    It carries exactly what the column carries and says the same things in the same
    order: what was ordered, what it was built into, what was done with it, and which
    photographs came out of it.  Only the axis changes.

    WHY A BAND AT ALL.  Turning the plate (see :data:`CHAN_CLEAR`) takes the image block
    from three units deep to two and leaves the panel's lower half about 40 per cent
    shorter.  What a turned plate cannot have beside it is a 25 mm column, because three
    constructs across need the width.  So the chain goes above the plate instead of beside
    it, and the arrow that used to run sideways out of the column now drops into a
    bracket that holds two of the plate's three COLUMNS.

    *bracket* is ``(x0, x1)``: the span of the two columns the shipped constructs
    produced.  The control column stands outside it, which is the panel's second statement
    that the three photographs are not three shipped designs.
    """
    arts = []
    ship = [r for r in mol if r["lead"]]
    rend = fig.canvas.get_renderer()
    lw, cwid, iwid = WET_BAND_W
    ca, cpw, cph = load_cartoon(WETLAB_CONSTRUCT)
    cw = cwid * CONSTRUCT_FRAC
    ch = cw * cph / cpw
    # Where the mark that holds the two shipped columns is drawn, and how much of the band
    # the chain may use before the arrow has to start.
    bx0, bx1, by = bracket
    # The chain stays inside the band it was given, whatever the drop to the bracket is.
    # When the bracket is further down than the band ends -- which is the full-width band,
    # where the plate's own qualifying lines stand between the two -- the connector covers
    # the difference and the chain does not grow into the row of tags under it.
    chain_h = min(h_in, by - y_in - WET_BAND_DROP)
    # The drawing takes what the band has left under its own caption, up to the height it
    # is drawn at in the column.  It is a box and the circle inside it is fitted to the
    # box's shorter side, so a short band gives a smaller embryo and never a flattened one.
    # THE TWO WORDS STAND OVER THE DRAWING IN THE BAND AND UNDER IT IN THE COLUMN, and
    # that is not a style choice.  The connector into the plate leaves the drawing's
    # bottom edge; set under the drawing, the caption is what the connector crosses, which
    # is what the first render of this band did to "inject into embryos".  Over it, the
    # two words are a heading on a picture, which is the habit the plate's own names
    # already follow.
    inj_h = min(WET_INJECT_BAND_H, chain_h - CHAN_CLEAR - 2 * LINE_H,
                embryo_h(iwid))
    assert inj_h >= 0.22, (
        f"the band is {h_in / MM:.1f} mm deep and leaves {inj_h / MM:.1f} mm for the "
        "injection drawing")
    aw = ARROW_W
    ah = aw * 2.03 / 6.29
    aa, _, _ = load_cartoon(ARROW_CARTOON)
    # THE CHAIN IS SET BY ITS OWN SPACING AND NOT BY WHERE THE BRACKET IS.  The first
    # version of this divided the slack into the four gaps so that the drawing landed over
    # the bracket's middle.  In the narrower of the two bands that asks for a negative gap
    # and in the wider one it sets five objects 20 mm apart, and neither reads as a chain.
    # So the gaps take :data:`WET_AIR`, grow no further than :data:`WET_BAND_AIR_MAX`, and
    # the connector covers whatever is left over, in either direction.
    centre = 0.5 * (bx0 + bx1)
    fixed = lw + aw + cwid + aw
    air = max(WET_AIR, min(WET_BAND_AIR_MAX, (centre - iwid / 2.0 - x_in - fixed) / 4.0))
    inject_x = x_in + fixed + 4 * air
    assert inject_x + iwid <= x_in + w_in + 1e-9, (
        f"the horizontal chain needs {(fixed + 4 * air + iwid) / MM:.1f} mm and the band "
        f"is {w_in / MM:.1f} mm")
    elbow = abs(inject_x + iwid / 2.0 - centre) > 0.02

    # 1. The shipped list.  Same lines, same two tones, same order as the column's: see
    # :data:`WET_SHIPPED` for what each line is for and why the order is not the score's.
    if WET_NOTES_ON:
        lst = block(fig, x_in, y_in, lw, LIST_LINES(ship) * LINE_H, z=2)
        arts.append(lst.text(0.0, 0.0, say(WET_SHIPPED), ha="left", va="top", fontsize=READ,
                             color=GREY["text"]))
    line = 1 if WET_NOTES_ON else 0
    for i, r in enumerate(ship):
        t = lst.text(0.0, line * LINE_H, say(r["label"]), ha="left", va="top",
                     fontsize=READ, color=STRUCT["text"] if r["imaged"] else DIM,
                     fontfamily=EMPH_CHAIN if r["imaged"] else FONT_CHAIN,
                     fontweight="bold" if r["imaged"] else "normal")
        arts.append(t)
        line += 1
        if not r["imaged"] and WET_NOTES_ON:
            arts.append(lst.text(WET_STATUS_INDENT, line * LINE_H, say(WET_NOT_IMAGED),
                                 ha="left", va="top", fontsize=READ,
                                 color=STRUCT["text"]))
            line += 1
    assert line == LIST_LINES(ship), (line, LIST_LINES(ship))

    # 2. The author's own arrow, pointing right, on the construct's own centre line.
    x = x_in + lw + air
    mid = y_in + ch / 2.0
    ax1 = ax_at(fig, x, mid - ah / 2.0, aw, ah)
    ax1.imshow(aa, aspect="auto", interpolation="lanczos")
    ax1.set_zorder(2)
    x += aw + air

    # 3. The construct, with its three parts named under it and each part's mark sampled
    # from the author's own art, exactly as the column does it.
    cwi, chi, cppi = draw_cartoon(fig, WETLAB_CONSTRUCT, x, y_in, cw, ch)
    swatch = sample_construct(ca)
    pb = block(fig, x, y_in + ch + LABEL_CLEAR, cwid, len(WET_PARTS) * LINE_H, z=2)
    for i, (word, mark) in enumerate(zip(WET_PARTS, swatch)):
        cyi = (i + 0.42) * LINE_H
        if mark is None:
            pb.plot([PART_MARK_W * 0.18, PART_MARK_W * 0.18, PART_MARK_W * 0.78],
                    [cyi + PART_MARK_H, cyi - PART_MARK_H, cyi - PART_MARK_H],
                    ls="-", lw=0.7, color=STRUCT["text"], solid_capstyle="butt",
                    clip_on=False)
            pb.plot([PART_MARK_W * 0.92], [cyi - PART_MARK_H], marker=">", ms=2.4,
                    color=STRUCT["text"], clip_on=False)
        else:
            pb.add_patch(matplotlib.patches.Rectangle(
                (0.0, cyi - PART_MARK_H), PART_MARK_W, 2 * PART_MARK_H,
                facecolor=mark, edgecolor="none", clip_on=False))
        arts.append(pb.text(PART_MARK_W + KEY_MARK_PAD, cyi, say(word), ha="left",
                            va="center", fontsize=READ, color=STRUCT["text"]))
    x += cwid + air

    # 4. The second arrow, then the injection drawing and the two lines that name it.
    ax2 = ax_at(fig, x, mid - ah / 2.0, aw, ah)
    ax2.imshow(aa, aspect="auto", interpolation="lanczos")
    ax2.set_zorder(2)
    x += aw + air
    blk = block(fig, x, y_in, iwid, 2 * LINE_H, z=2)
    arts.append(blk.text(0.0, 0.0, say(WET_INJECT), ha="left", va="top", fontsize=READ,
                         color=STRUCT["text"]))
    arts.append(blk.text(0.0, LINE_H, say(WET_MOSAIC), ha="left", va="top",
                         fontsize=READ, color=GREY["text"]))
    inj_y = y_in + 2 * LINE_H + CHAN_CLEAR
    embryo_art = draw_embryos(fig, x, inj_y, iwid, inj_h)

    # 5. THE STEP INTO THE PHOTOGRAPHS: the author's arrow turned to point down, into a
    # bracket that spans the two columns the shipped constructs produced.
    H_fig = fig.get_size_inches()[1]
    arrow_h = WET_BAND_DROP * 0.78
    ax3 = ax_at(fig, centre - (arrow_h * 2.03 / 6.29) / 2.0,
                by - WET_BAND_DROP, arrow_h * 2.03 / 6.29, arrow_h)
    ax3.imshow(np.rot90(aa, 3), aspect="auto", interpolation="lanczos")
    ax3.set_zorder(2)
    gax = fig.add_axes([0.0, 0.0, 1.0, 1.0], zorder=2)
    gax.set_xlim(0, fig.get_size_inches()[0])
    gax.set_ylim(H_fig, 0)
    gax.set_axis_off()
    gax.patch.set_alpha(0.0)
    # Out of the drawing's bottom edge and into the arrow, in the bracket's own weight and
    # ink so the connector and the mark it lands on read as one object.  It takes a corner
    # when the chain's own spacing does not end it over the bracket's middle.
    # It stays inside the band.  In the full-width layout the chain fills the band and
    # the bracket is further down than the band ends, so an elbow set below the chain ran
    # its horizontal leg through the plate's own first qualifier: "the elbow connector
    # beneath the embryo runs through the acquisition note around 'exposure-matched:
    # compare pattern'."
    ey = min(y_in + chain_h + 0.045, y_in + h_in - 0.012)
    if elbow:
        gax.plot([inject_x + iwid / 2.0, inject_x + iwid / 2.0, centre],
                 [inj_y + inj_h, ey, ey], ls="-", lw=BRACKET_LW, color=STRUCT["text"],
                 solid_capstyle="butt", clip_on=False)
        gax.plot([centre, centre], [ey, by - WET_BAND_DROP],
                 ls="-", lw=BRACKET_LW, color=STRUCT["text"], solid_capstyle="butt",
                 clip_on=False)
    else:
        gax.plot([centre, centre], [inj_y + inj_h, by - WET_BAND_DROP],
                 ls="-", lw=BRACKET_LW, color=STRUCT["text"], solid_capstyle="butt",
                 clip_on=False)
    gax.plot([bx0, bx1], [by, by], ls="-", lw=BRACKET_LW,
             color=STRUCT["text"], solid_capstyle="butt", clip_on=False)
    for xx in (bx0, bx1):
        gax.plot([xx, xx], [by, by + BRACKET_ARM], ls="-", lw=BRACKET_LW,
                 color=STRUCT["text"], solid_capstyle="butt", clip_on=False)

    # The same four statements the column asserts, because they are statements about the
    # run and not about a layout.
    assert len(ship) == 3 and sum(r["imaged"] for r in ship) == len(IMAGED), ship
    assert WET_SHIPPED.split()[0] == str(len(ship)), (WET_SHIPPED, len(ship))
    assert [r["imaged"] for r in ship] == [True, True, False], ship
    assert [r["label"] for r in ship[:2]] == sorted(r["label"] for r in ship[:2]), ship
    assert {r["id"] for r in ship if not r["imaged"]} == {"ISM_NOTO16_C03_foxa2"}, ship

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    over = [t.get_text() for t in arts
            if t.get_window_extent(rend).x1 / fig.dpi > x_in + w_in + 1e-6]
    assert not over, f"a wet-lab line runs past the band: {over}"
    low = [t.get_text() for t in arts
           if H_fig - t.get_window_extent(rend).y0 / fig.dpi > y_in + chain_h + 1e-6]
    assert not low, f"a wet-lab line runs under the band's chain: {low}"
    return (arts, [(WETLAB_CONSTRUCT, cwi * 25.4, chi * 25.4, cppi)], chain_h,
            (centre, (bx0, bx1)), embryo_art)


# ------------------------------------------------------------------------- compose
def main():
    mol, drift, margins, n_ranked = load_designs()
    rescore = reconcile_rescored(mol)
    baseline, baseline_note = load_endogenous()
    base = baseline[0] if baseline else None
    opened, n_open, n_base = _assert_open_means_fail(mol, base)
    # "unscored" ON THE CONTROL'S NAME LINE, PROVED AGAINST BOTH SCORED TABLES.  The
    # control arm is a tbxta control element on its own promoter and no oracle in this
    # work scored it, so the grid's first row carries no mark anywhere in the plot.  The
    # word would be a false statement the moment a future run scored that element, which
    # is what this fails on.  ``methods.tex``'s own statement of the arm is read by
    # :func:`verify_imaging_facts`.
    assert CONTROL[0] not in DESIGN, CONTROL[0]
    drawn_marks = {DESIGN[k][0] for k in DESIGN} | {b["name"] for b in (base or [])}
    assert CONTROL_ROW_NAME not in drawn_marks, (
        f"{CONTROL_ROW_NAME!r} now carries a mark in the plot; the row label may no "
        "longer say 'unscored'")
    assert CONTROL_NOTE.startswith("(unscored"), CONTROL_NOTE
    provenance = verify_run_facts()
    stage, imaging = verify_imaging_facts()
    frames, micro_man = load_micro()
    # THE REPORTER'S GREEN IS READ OFF THE MICROSCOPE BEFORE ANYTHING IS DRAWN, because
    # two of the author's glyphs are recoloured to it and :func:`recolour_reporter`
    # refuses to run until it has been.  See :data:`REPORTER_SV`.
    green_fact = verify_reporter_green(frames)
    probe = frames[GRID_ROWS[0][1]][0]
    aspect = probe.shape[1] / probe.shape[0]
    crop_shares = measure_crop_refusal(frames)

    yolks = measure_yolks(frames)

    # Geometry, in absolute inches from the figure's top-left.
    #
    # A full-width chain of four handoffs across the top, then three columns under it that
    # share a top line and a bottom line: the design plot, the wet-lab schematic, the
    # embryos.  The author set that sequence: "Place it between the design plot and the
    # microscopy, so the panel reads design -> construct -> embryo."
    #
    # Where the width went.  Round 19 ran two columns, an 82 mm dumbbell plot and a 78 mm
    # image block.  The author's judgement on the first of those: "the 1D log-gap plot is
    # pretty misleading as it takes up a huge space under the left bottom, whereas it does
    # not convey much information."  The scatter that replaced it needs 55 mm, which pays
    # for a 24 mm wet-lab column and gives the image block 80 mm.
    W = width_in("full")
    MARGIN_L, MARGIN_R = 0.055, 0.090
    COLS_GAP = 0.150
    TOP = 0.270 if TAGS else 0.200     # first ink of the strip
    # Where the first tag starts, clear of the panel letter it shares a line with.
    LETTER_INDENT = 0.175
    BAND_GAP = 0.130                   # strip's last line to the tag row under it
    TAG_H = 0.210
    PAD = 0.075
    STRIP_X = MARGIN_L
    STRIP_W = W - MARGIN_L - MARGIN_R
    # The top of the three columns: everything above it is the strip and the tag row.
    TOP2 = TOP + STRIP_H + BAND_GAP + (TAG_H if TAGS else 0.0)

    # Height of the plot's furniture below its axes: the tick marks, the tick labels, the
    # axis label and the line that says what B is, all at READ.  The bottom-edge check at
    # the end of this function fails the build if it drifts.
    AXIS_FURNITURE = 0.400 if AXIS_TB_ON else AXIS_FURNITURE_LEAN
    PLATE_MODE = "rows" if VARIANT == "v1" else "cols"
    CHAIN_MODE = {"v1": "column", "v2": "band-right", "v3": "band-full"}[VARIANT]
    # 24 mm, up from 23 in round 28's second pass: the longest string in the column is
    # now C03's status, "not shown, negative", at 21.5 mm plus its indent.  It is a column
    # only in v1.
    WETLAB_W = 0.960 if CHAIN_MODE == "column" else 0.0
    # HOW THE WIDTH IS DIVIDED, AND IT IS SOLVED RATHER THAN TYPED.
    #
    # Rounds 19 to 27 typed MICRO_W and let the rest fall out, and every round since 22
    # has spent a paragraph arguing about which column gives up two millimetres.  Three
    # constraints decide it instead, and a bisection finds the one width that meets them:
    #
    #  1. the scatter is SQUARE, which the author ruled on 2026-10-27;
    #  2. the two outer columns share a bottom line, which they have since round 19;
    #  3. the scatter's x axis keeps a floor, because the two top discs print about
    #     0.25 mm apart on a 43 mm axis and :func:`draw_scatter` fails under that.
    #
    # The scatter's column grows with its own width and the image block's height falls
    # with the width it is given, so exactly one split satisfies (1) and (2), and the
    # floor in (3) is what stops the solver from handing the plate everything.
    AX_FLOOR = 1.85
    # A full-width chain band to the columns under it.  v3 is the only layout with two
    # rows of tags, and the second row stands ON the band's own last line rather than
    # under it: the band is 20 mm deep and its deepest element stops 4 mm short of that
    # line, so reserving a further 5.3 mm for the tags was 5.3 mm of white.  Whether the
    # chain and the tags actually clear each other is measured below and not assumed.
    BAND_GAP2 = 0.030
    usable = W - MARGIN_L - MARGIN_R - COLS_GAP * (2 if WETLAB_W else 1) - WETLAB_W

    def left_h(L):
        """The scatter column's height: the key, a square plot, and the axis furniture."""
        return KEY_H + (L - YAXIS_W) + AXIS_FURNITURE

    def right_h(M):
        """The image block's height, plus the chain band when the chain stands over it."""
        band = WET_BAND_MIN_H if CHAIN_MODE == "band-right" else 0.0
        return band + micro_block_h(M, aspect, PLATE_MODE)

    lo, hi = AX_FLOOR + YAXIS_W, usable - 1.60
    assert lo < hi, (lo, hi)
    for _ in range(90):
        midL = 0.5 * (lo + hi)
        if left_h(midL) < right_h(usable - midL):
            lo = midL
        else:
            hi = midL
    LEFT_W = max(AX_FLOOR + YAXIS_W, 0.5 * (lo + hi))
    MICRO_W = usable - LEFT_W
    MICRO_X = W - MARGIN_R - MICRO_W
    WETLAB_X = MICRO_X - COLS_GAP - WETLAB_W if WETLAB_W else MARGIN_L

    col_w, img_h = micro_tile(MICRO_W, aspect, PLATE_MODE)
    GRID_H = micro_height(img_h, PLATE_MODE)
    if CHAIN_MODE == "band-right":
        # The chain stands over the plate, inside the right column, and takes whatever the
        # solver could not give the plate.  The two columns still share a bottom line.
        BAND_H = max(WET_BAND_MIN_H, left_h(LEFT_W) - GRID_H)
        TOP3, MICRO_Y = TOP2, TOP2 + BAND_H
        LOWER_H = max(left_h(LEFT_W), BAND_H + GRID_H)
    elif CHAIN_MODE == "band-full":
        # The chain runs across the whole page under the tag row, and the two columns
        # start under it.  What this buys is room for the art; what it costs is its own
        # height, and :func:`main` prints both.
        BAND_H = WET_BAND_FULL_H
        TOP3 = MICRO_Y = TOP2 + BAND_H + BAND_GAP2
        LOWER_H = max(left_h(LEFT_W), GRID_H)
    else:
        BAND_H = 0.0
        TOP3 = MICRO_Y = TOP2
        LOWER_H = max(left_h(LEFT_W), GRID_H)
    BOT = TOP3 + LOWER_H
    H = BOT + PAD

    PLOT_Y = TOP3 + KEY_H
    PLOT_H = BOT - AXIS_FURNITURE - PLOT_Y
    AX_W = LEFT_W - YAXIS_W
    assert AX_W > 1.60, f"the scatter's x axis collapsed to {AX_W * 25.4:.1f} mm"
    # THE SCATTER IS SQUARE, AND THE AUTHOR SET THAT ON 2026-10-27: "the scatter plot can
    # have 1:1 ratio for x:y".  Rounds 19 to 27 asserted a 2:1 ceiling instead -- "a
    # Pareto picture is read as a shape, so neither axis may be drawn at more than twice
    # the other" -- and the author has overruled it.  The check is re-pointed and not
    # removed: it still fails, and it fails tighter than it did, because the thing it now
    # guards is an instruction rather than a judgement.  The tolerance is the millimetre
    # the solver's own bisection leaves.
    assert abs(PLOT_H / AX_W - 1.0) <= 0.025, (
        f"the scatter is {AX_W * 25.4:.1f} x {PLOT_H * 25.4:.1f} mm and the author asked "
        "for 1:1")
    # THE TILE FLOOR, RE-POINTED FOR THE SAME REASON AND BY THE SAME INSTRUCTION.  It was
    # 36.5 mm, set in round 18 against a round-17 finding that a 25 x 13 mm tile left the
    # puncta uninspectable, and two later rounds pushed the block UP on reviews asking for
    # bigger tiles.  The author, 2026-10-27: "the fish images can be a bit smaller", and
    # "panel c's lower half must not outweigh panel b".  So the floor comes down to 28 mm,
    # which is still above the width round 17 failed at, and it is still a floor: a layout
    # that would print a 25 mm tile fails the build.
    assert col_w / MM >= 28.0, f"a tile is {col_w / MM:.1f} mm wide"
    # The plate may not grow either.  Two rounds raised it on review findings the author
    # has now ruled against, so the ceiling is written down where the next round will see
    # it before it re-raises them.
    assert col_w / MM <= 36.0, (
        f"a tile is {col_w / MM:.1f} mm wide; the author asked for smaller tiles on "
        "2026-10-27 and two earlier rounds had pushed them the other way")

    fig = plt.figure(figsize=(W, H))
    panel_letter(fig, PANEL_LETTER, 0.0, 0.995)

    lines, author_glyphs, faces, card_w = draw_run_strip(fig, STRIP_X, TOP, STRIP_W)

    # The tag row names the three blocks under the strip, and each names a stage of the
    # chain: predicted at 16 hpf, built, imaged at 48-53.  The strip is named too, so the
    # four read designed, predicted, built, imaged.
    if TAGS:
        tags = []
    
        def tag(x_in, y_in, word, w_in):
            b = block(fig, x_in, y_in, w_in, TAG_H, z=2)
            t = b.text(0.0, 0.0, say(word), ha="left", va="top", fontsize=BODY,
                       color=STRUCT["text"])
            tags.append(t)
            return t
    
        # The first tag stands beside the panel letter rather than under it.  The strip is the
        # panel's first block and its tag has nowhere above it to go; indented past the letter,
        # the two read as one line, which is how a panel letter and a block name usually set.
        tag_designed = tag(LETTER_INDENT, TOP - TAG_H, "designed", STRIP_W - LETTER_INDENT)
        # ROUND 23 DROPS THE STAGE FROM THIS TAG.  The design column gave 4 mm to the image
        # block and the tag measured 48 mm in a 49.8 mm column: set beside the next tag it
        # read "Zebrahub)built".  What left is the one fact on it that is stated elsewhere --
        # the orchestrator's card is "notochord, 16 hpf", which is the stage these activities
        # are predicted at and the stage the run asked for.  The checkpoint stays, because
        # Methods requires it beside every reported activity.  The three tags are measured
        # against their neighbours below.
        # WHERE THE THREE TAGS STAND DEPENDS ON WHERE THEIR BLOCKS STAND, and the three
        # layouts put them in three places.  In v1 the blocks are three columns on one line.
        # In v2 the chain stands over the plate, so "built" heads the band and "imaged" heads
        # the plate under it, both in the right column.  In v3 the chain is a full-width band
        # and "built" heads it on its own line, with the two columns' tags on the line under.
        tag_pred = tag(MARGIN_L, TOP3 - TAG_H, f"predicted ({ORACLE_NAME})", LEFT_W)
        if CHAIN_MODE == "column":
            tag_built = tag(WETLAB_X, TOP2 - TAG_H, "built", WETLAB_W)
            tag_imaged = tag(MICRO_X, TOP2 - TAG_H, f"imaged, {stage}", MICRO_W)
            tag_row = (tag_pred, tag_built, tag_imaged)
        elif CHAIN_MODE == "band-right":
            tag_built = tag(MICRO_X, TOP2 - TAG_H, "built", MICRO_W)
            tag_imaged = tag(MICRO_X, MICRO_Y - TAG_H, f"imaged, {stage}", MICRO_W)
            tag_row = (tag_pred, tag_built)
        else:
            tag_built = tag(MARGIN_L, TOP2 - TAG_H, "built", STRIP_W)
            tag_imaged = tag(MICRO_X, TOP3 - TAG_H, f"imaged, {stage}", MICRO_W)
            tag_row = (tag_pred, tag_imaged)
    else:
        tags = []
        tag_designed = tag_pred = tag_built = tag_imaged = None
        tag_row = ()

    # ROUND 26 TOOK "one magnification" OFF THE TAG ROW, AND THE CLAIM DID NOT LEAVE THE
    # BUILD.  The round-25 review counted "roughly 150 words ... competing with the
    # images" and asked for the imaging qualification to be consolidated.  Of the strings
    # over the image block this is the one a reader does not need in order to read the
    # pictures: it says the six tiles share a magnification, which matters only to the
    # single scale bar, and :func:`draw_micro` asserts that one printed width and one
    # frame aspect hold for all six on every build.  The caption carries the sentence
    # (see the note at the head of this file); the plate no longer spends two words on
    # it, and the two words paid for "not C01" and "Δ".
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()

    key_art, key_w, ring_ratio = draw_key(fig, MARGIN_L, TOP3, LEFT_W, mol, base,
                                          n_ranked)

    plot = draw_scatter(fig, MARGIN_L, PLOT_Y, LEFT_W, PLOT_H, mol, base)
    tb_art, names, plot_ax = plot["tb"], plot["names"], plot["ax"]

    # WHERE THE WET-LAB CHAIN ENDS: a bracket that holds the two units the shipped
    # constructs produced, and no other.  The control is the plate's FIRST unit and stands
    # outside the mark, which is the panel's second statement that the three photographs
    # are not three shipped designs.  Both forms of the mark are derived from
    # :func:`micro_height`'s own geometry, so the bracket and the plate cannot disagree.
    n_control = len(GRID_ROWS) - len(IMAGED)
    if PLATE_MODE == "cols":
        # Turned plate: the units are COLUMNS, so the bracket is horizontal and spans the
        # two rightmost of the three, from the left edge of the first shipped column to
        # the right edge of the last.
        first = MICRO_X + n_control * (col_w + COL_GAP)
        # The arm sits between the plate's two qualifying lines and the column names, so
        # it holds the two units and not the sentence that governs all three.
        bracket = (first - COL_GAP / 2.0,
                   MICRO_X + (len(GRID_ROWS) - 1) * (col_w + COL_GAP) + col_w,
                   MICRO_Y + caveat_h("cols") + HEAD_GAP * 0.35)
        control_edge = MICRO_X + n_control * col_w + (n_control - 1) * COL_GAP
        assert control_edge < bracket[0], (control_edge, bracket)
        assert MICRO_X <= bracket[0] < bracket[1] <= MICRO_X + MICRO_W + 1e-9, bracket
    else:
        micro_rows_y = MICRO_Y + caveat_band("rows") + NAME_H + HEAD_GAP
        tops, rows_bot = row_tops(micro_rows_y, img_h)
        bracket = (tops[n_control][0], rows_bot)
        assert MICRO_Y < bracket[0] < bracket[1] <= BOT, (bracket, MICRO_Y, BOT)
        # The control's own tiles end above the bracket's top arm.
        control_edge = tops[n_control - 1][0] + unit_h(img_h, tops[n_control - 1][1])
        assert control_edge < bracket[0], (control_edge, bracket)

    if CHAIN_MODE == "column":
        (wet_art, wet_glyphs, wet_stack, wet_bracket,
         inject) = draw_wetlab(fig, WETLAB_X, TOP2, WETLAB_W, GRID_H, mol, COLS_GAP,
                               bracket)
    else:
        band_x = MARGIN_L if CHAIN_MODE == "band-full" else MICRO_X
        band_w = STRIP_W if CHAIN_MODE == "band-full" else MICRO_W
        # THE CHAIN GETS THE WHOLE BAND, INCLUDING THE DEPTH THE PLATE'S OWN TAG STANDS
        # IN.  The first render took that line off the top and the injection drawing was
        # left an 8 mm chorion, which is a dot; the author asked for the step BACK, so a
        # step a reader cannot see is not an answer.  The tag and the chain do not in fact
        # compete: the tag is 30 mm of type at the band's left edge on its last line, and
        # what the chain puts there is the shipped list, which is five lines deep and
        # stops 6 mm above it.  That is measured below rather than assumed.
        (wet_art, wet_glyphs, wet_stack, wet_bracket,
         inject) = draw_wetlab_band(fig, band_x, TOP2, band_w, BAND_H, mol, bracket)

    (shown, green, green_ratio, caveat_art, bar, unit_names, heads,
     tile_area, tile_asp, grid_h, grid_img_h, grid_col_w, framed,
     yolk_art) = draw_micro(
        fig, MICRO_X, MICRO_Y, MICRO_W, frames, aspect, micro_man, yolks, PLATE_MODE)
    assert abs(grid_h - GRID_H) < 1e-9, (grid_h, GRID_H)

    fig.canvas.draw()
    rend = fig.canvas.get_renderer()

    # The strip's last line must clear the tag under it, and no card may run off the page.
    if TAGS:
        strip_bot = H - min(t.get_window_extent(rend).y0 for _, t in lines) / fig.dpi
        tag_top = H - max(t.get_window_extent(rend).y1
                          for t in (tag_pred, tag_built, tag_imaged)) / fig.dpi
        assert tag_top - strip_bot >= 1.2 * MM, (
            f"the tag row stands {(tag_top - strip_bot) / MM:.2f} mm under the strip")
        right = max(t.get_window_extent(rend).x1 for _, t in lines) / fig.dpi
        assert right <= W - MARGIN_R + 1e-6, (
            f"a card line runs {(right - W + MARGIN_R) / MM:.2f} mm past the panel")
    
        # The key stands between the tag that names the plot and the plot's own first ink.
        key_top = H - max(t.get_window_extent(rend).y1 for t in key_art) / fig.dpi
        key_bot = H - min(t.get_window_extent(rend).y0 for t in key_art) / fig.dpi
        pred_bot = H - tag_pred.get_window_extent(rend).y0 / fig.dpi
        assert key_top - pred_bot >= 0.6 * MM, (
            f"the key stands {(key_top - pred_bot) / MM:.2f} mm under its own tag")
        assert PLOT_Y - key_bot >= 0.4 * MM, (
            f"the key's last line is {(PLOT_Y - key_bot) / MM:.2f} mm off the plot block")
    
        # Each tag stands on the left edge of its own block, whichever block that is.
        tag_left = [t.get_window_extent(rend).x0 / fig.dpi for t in tags]
        anchors = {"column": [LETTER_INDENT, MARGIN_L, WETLAB_X, MICRO_X],
                   "band-right": [LETTER_INDENT, MARGIN_L, MICRO_X, MICRO_X],
                   "band-full": [LETTER_INDENT, MARGIN_L, MARGIN_L, MICRO_X]}[CHAIN_MODE]
        off = [abs(a - b) for a, b in zip(tag_left, anchors)]
        assert max(off) <= 0.6 * MM, (
            "a tag does not stand on its own block's left edge: "
            + ", ".join(f"{t.get_text()!r} {o / MM:+.2f} mm" for t, o in zip(tags, off)))
        # No tag may run into the block beside it.  The round-23 render had the design
        # column's tag printing "Zebrahub)built" after the column lost 4 mm to the images.
        neighbours = [(tag_pred, WETLAB_X if CHAIN_MODE == "column" else MICRO_X,
                       "wet-lab column" if CHAIN_MODE == "column" else "image block")]
        if CHAIN_MODE == "column":
            neighbours.append((tag_built, MICRO_X, "image block"))
        for t, limit, who in neighbours:
            assert t.get_window_extent(rend).x1 / fig.dpi <= limit - 0.5 * MM, (
                f"the tag {t.get_text()!r} runs into the {who}")
        # The tags that head blocks standing side by side share one baseline.  Which tags
        # those are is the layout's: see where they were placed, above.
        base_ys = [t.get_window_extent(rend).y0 / fig.dpi for t in tag_row]
        assert max(base_ys) - min(base_ys) <= 0.2 * MM, "ragged tags"
        # The first tag may not run into the panel letter it stands beside.
        letter = [t for t in fig.findobj(matplotlib.text.Text)
                  if t.get_text().strip() == PANEL_LETTER]
        assert len(letter) == 1, letter
        gap = (tag_designed.get_window_extent(rend).x0
               - letter[0].get_window_extent(rend).x1) / fig.dpi
        assert gap >= 1.0 * MM, f"'designed' stands {gap / MM:.2f} mm off the panel letter"
    else:
        # No tag row: the three blocks under the strip start on one line, clear of the strip.
        strip_bot = H - min(t.get_window_extent(rend).y0 for _, t in lines) / fig.dpi
        right = max(t.get_window_extent(rend).x1 for _, t in lines) / fig.dpi
        assert right <= W - MARGIN_R + 1e-6, (
            f"a card line runs {(right - W + MARGIN_R) / MM:.2f} mm past the panel")
        firsts = {"key": H - max(t.get_window_extent(rend).y1 for t in key_art) / fig.dpi,
                  "shipped list": H - wet_art[0].get_window_extent(rend).y1 / fig.dpi,
                  "plate heads": H - max(t.get_window_extent(rend).y1 for t in heads) / fig.dpi}
        assert min(firsts.values()) - strip_bot >= 1.2 * MM, (
            f"a block under the strip starts {(min(firsts.values()) - strip_bot) / MM:.2f} mm "
            f"under it: {firsts}")
        assert max(firsts.values()) - min(firsts.values()) <= 0.6 * MM, (
            f"the three blocks under the strip do not start on one line: {firsts}")
        key_bot = H - min(t.get_window_extent(rend).y0 for t in key_art) / fig.dpi
        assert PLOT_Y - key_bot >= 0.4 * MM, (
            f"the key's last line is {(PLOT_Y - key_bot) / MM:.2f} mm off the plot block")
        heat_line = HEAT_PLACED["line"]
        heat_gy, heat_gh = HEAT_PLACED["grid"]
        assert abs(heat_gy + heat_gh / 2.0 - heat_line) < 0.02 * MM, (
            f"the heatmap's centre stands {(heat_gy + heat_gh / 2.0 - heat_line) / MM:+.2f} mm "
            "off the arrows' line")
        heat_ky, heat_kh = HEAT_PLACED["key"]
        assert heat_ky + heat_kh < heat_gy, "the heatmap's key is not above the heatmap"
    # The tag row's last cell is the tag itself and nothing follows it on that line.
    # ROUND 28, SECOND PASS, PUT THE MAGNIFICATION BACK, on the plate's own qualifier
    # line and not on the tag row: see :data:`MICRO_CAVEAT` for the two reviews that
    # asked where the other four tiles' scale was.  What this now refuses is the tag-row
    # version, which is what round 26 measured as a crowded line.
    assert not [t for t in fig.findobj(matplotlib.text.Text)
                if "magnification" in t.get_text()], "the magnification line came back"

    # No column may run into the one beside it.  It is measured on every string the
    # columns place, because the scatter's names sit at data positions and the wet-lab
    # chain's sit under art that is fitted to a box.
    left_limit = WETLAB_X if CHAIN_MODE == "column" else MICRO_X
    left_who = "wet-lab column" if CHAIN_MODE == "column" else "image block"
    for t in list(names) + list(plot["notes"]) + [tb_art] + list(key_art):
        assert t.get_window_extent(rend).x1 / fig.dpi <= left_limit - 0.5 * MM, (
            f"{t.get_text()!r} runs into the {left_who}")
    if CHAIN_MODE == "column":
        for t in wet_art:
            assert t.get_window_extent(rend).x1 / fig.dpi <= MICRO_X - 0.5 * MM, (
                f"{t.get_text()!r} runs into the image block")
    else:
        # The chain uses the whole band and a tag stands on the band's last line, so the
        # two are measured against each other rather than kept apart by a reserved strip:
        # see where :func:`draw_wetlab_band` is called and :data:`BAND_GAP2`.
        for tg in ((tag_imaged,) if CHAIN_MODE == "band-right"
                   else (tag_pred, tag_imaged)):
            tb = tg.get_window_extent(rend)
            hit = [t.get_text() for t in wet_art
                   if t.get_window_extent(rend).overlaps(tb)]
            assert not hit, f"the chain runs into the tag {tg.get_text()!r}: {hit}"

    # The caveat is the first ink of the image block and stands over every tile it
    # qualifies: it was a footer once, read after the comparison it refuses had been made.
    # One qualifier line when the plate is set as rows and two when it is turned: the
    # yolk line left with the label the author dropped, and the control's note joins this
    # block only in the turned layout.  Whatever is here has to be led properly.
    leads = [((a.get_window_extent(rend).y0 - b.get_window_extent(rend).y1) / fig.dpi)
             for a, b in zip(caveat_art, caveat_art[1:])]
    assert all(v >= 0.3 * MM for v in leads), (
        "the lines over the grid stand "
        + ", ".join(f"{v / MM:+.2f}" for v in leads) + " mm apart")
    if caveat_art:
        cav_bot = H - min(t.get_window_extent(rend).y0 for t in caveat_art) / fig.dpi
        first_tile_top = (MICRO_Y + caveat_h(PLATE_MODE) + HEAD_GAP
                          + (name_slots("cols")[0] + LABEL_CLEAR if PLATE_MODE == "cols"
                             else NAME_H + HEAD_GAP + name_slots("rows")[0] + LABEL_CLEAR))
        assert cav_bot < first_tile_top, "the caveat is not above the images"
    for t in caveat_art:
        assert t.get_window_extent(rend).x1 / fig.dpi <= MICRO_X + MICRO_W + 1e-6, (
            f"{t.get_text()!r} runs past the image block")
    # The row names run across the block's whole width and the control's carries a note
    # that round 26 lengthened, so the line that identifies a photograph is measured too.
    for t in unit_names:
        assert t.get_window_extent(rend).x1 / fig.dpi <= MICRO_X + MICRO_W + 1e-6, (
            f"the row label {t.get_text()!r} runs past the image block")

    # The outer two columns share a bottom line, measured on the rendered artists.
    #
    # v3 IS THE ONE THAT CANNOT, AND THE NUMBER IS PRINTED RATHER THAN HIDDEN.  A
    # full-width chain band pushes both columns down by its own height, and the plate is
    # the shorter of the two, so white is left under it.  Widening the plate to close the
    # gap would take the tile past the ceiling the author set on 2026-10-27, and
    # narrowing the scatter would take it under the floor its two top discs need.  So the
    # ragged edge is v3's price, it is measured here, and v1 and v2 still fail on it.
    bottoms = {
        "plot definition line": H - tb_art.get_window_extent(rend).y0 / fig.dpi,
        "image grid": MICRO_Y + GRID_H,
    }
    spread = max(bottoms.values()) - min(bottoms.values())
    if CHAIN_MODE != "band-full":
        assert spread <= 0.06, f"ragged bottom edge: {spread * 25.4:.2f} mm, {bottoms}"

    turns, turns_note = verify_turn_counts(fig)
    role_hits, heavy, tone_gap = _assert_colour_meanings(fig, mol)
    out = save_all(fig, OUT_STEM)
    text = audit_text(out["svg"])
    weight, weight_ratio = (({}, float("nan")) if LIGHT_ONLY
                            else measure_weight(fig, out["png"], names, mol))
    embedded = check_embedded(out["pdf"])
    print("  every glyph is in the PDF at its own pixels, read back from the file: "
          + ", ".join(f"{n} {pw}x{ph} px {ppi:.0f} ppi" for n, pw, ph, ppi in embedded))

    # THE PROVENANCE RECORD, WRITTEN BY THE BUILD THAT MADE THE FIGURE.
    #
    # Round 28 is the first round of this panel that draws anything neither the author
    # made nor the data determined, so it is the first that owes a record naming what.
    # The record is written here, from the same variables that drew the panel, which is
    # the whole point of ``provenance.py``: a table kept by hand goes stale the first
    # time someone re-renders and forgets it.
    prov = Provenance(f"panel_fig1c_{VARIANT}",
                      title="One agent run, from the design request to live embryos",
                      claim="Four of five distinct designs clear the 50 per cent "
                            "off-target rule and none of twenty natural notochord "
                            "windows does; three designs were built and two reached an "
                            "embryo")
    prov.script(__file__)
    for p, note in ((CSV_DESIGNS, "the five molecules, re-scored at the canonical "
                                  "epsilon by this build"),
                    (CSV_ENDO, "the twenty natural windows, same scaffold, oracle and "
                               "SLURM job as the designs"),
                    (CSV_RESCORED, "the designs re-scored in that same job, which is "
                                   "what reconciles the two tables"),
                    (MICRO_MANIFEST, "every drawn frame's SHA-256, re-computed before a "
                                     "pixel is drawn"),
                    (CARTOON_MANIFEST, "every drawn glyph's crop box and SHA-256")):
        prov.data(p, note=note)
    # THE GLYPH'S OWN FILE NAME AND NOT THE ROLE THAT DREW IT.  ``author_glyphs`` carries
    # (role key, glyph name, ...) and the first version of this recorded the role, so the
    # record named five files that do not exist and `provenance.check()` would have
    # reported all five as missing.  Every path written here has to resolve, which the
    # assert below requires of the whole record.
    def _art(path, note, **kw):
        """One piece of the author's art, said to be unmodified unless it was recoloured.

        THE RECORD CANNOT DRIFT FROM WHAT WAS DRAWN.  Every glyph the build recoloured has
        to arrive here with its modification named, and every glyph it did not has to
        arrive without one: the two sets are compared against :data:`RECOLOUR_SEEN` below,
        which only holds a name once :func:`recolour_reporter` has actually changed it.
        """
        stem = os.path.basename(path).rsplit(".", 1)[0]
        extra = {}
        if stem in RECOLOUR_SEEN:
            share, _, _ = RECOLOUR_SEEN[stem]
            extra = dict(
                modified=True, modification="recoloured, hue only",
                colour_before={"wetlab_reporter_construct": "red",
                               "embryo_stage_1": "blue",
                               "embryo_stage_6": "blue"}[stem],
                colour_after=REPORTER_GREEN,
                pixels_changed=f"{share:.2%}",
                authorised="the author, 2026-10-27: green everywhere the reporter is "
                           "drawn.  This is a departure from the rule that reused art "
                           "keeps the author's colours")
            note += (f"  RECOLOURED WITH THE AUTHOR'S AUTHORISATION: hue only, "
                     f"{share:.2%} of its pixels; saturation, value, the soft edges, the "
                     f"yolk's yellow and the body's tan are untouched and counted")
        # ``provenance.reused_art`` takes three arguments and returns the entry it wrote.
        # The modification fields are set on that entry rather than passed, because
        # ``provenance.py`` is shared across the lab's figures and is not this panel's to
        # change.
        entry = prov.reused_art(path, note=note, **kw)
        entry.update(extra)
        return entry

    for _, name, w_mm, h_mm, ppi in author_glyphs:
        _art(f"{CARTOON_DIR}/{name}.pdf",
             f"the author's own vector art, clipped and never redrawn; drawn "
             f"{w_mm:.1f} x {h_mm:.1f} mm at {ppi:.0f} ppi",
             source="figures/Fig_agent_architecture.pdf")
    _art(f"{CARTOON_DIR}/{WETLAB_CONSTRUCT}.pdf",
         "the reporter construct, drawn whole and fitted to a box",
         source="figures/Fig_agent_architecture.pdf")
    # THE AUTHOR'S OWN EMBRYOS, from their CONCEPT cartoon and not from the architecture
    # figure the rest of the art comes from: see :data:`EMBRYO_STAGES`.
    for name, w_mm, h_mm, ppi in inject:
        _art(f"{CARTOON_DIR}/{name}.pdf",
             f"drawn {w_mm:.1f} x {h_mm:.1f} mm at {ppi:.0f} ppi, fitted to a box and "
             "never stretched",
             source="figures/Fig_agent_ concept/cartoons/"
                    "synthetic_promoter_zebrafish_ct_tp.pdf")
    prov.data(CONCEPT_MANIFEST,
              note="SHA-256, byte count, page box and 300 ppi print ceiling per stage")
    for _, merge_png, sig_png in GRID_ROWS:
        for nm in (merge_png, sig_png):
            prov.manual(f"{MICRO_DIR}/{nm}", author="Yang-Joon Kim",
                        tool="confocal micrograph, extracted with pdfimages",
                        note="real experimental data, drawn as acquired: no inversion, "
                             "no per-tile scaling, no gamma, no crop")
    # NOTHING ON THIS PANEL IS AGENT-MADE ART, and an earlier pass of this round had one
    # thing that was.  It drew a needle at a one-cell embryo from primitives, because the
    # architecture figure's wet-lab block holds no injection drawing.  The author's own
    # drawing of the step exists in their concept cartoon and is placed instead, so the
    # record carries no `agent` asset.
    assert not [a for a in prov.record["assets"] if a["kind"] == "agent"], (
        "something on this panel is agent-made and the note above says otherwise")
    prov.assertion("the microscopy is drawn as acquired",
                   passed=True, value=f"{len(shown)} frames checked by "
                                      "_assert_as_acquired")
    prov.assertion("the scatter is square, which the author set on 2026-10-27",
                   passed=True, value=f"{AX_W * 25.4:.1f} x {PLOT_H * 25.4:.1f} mm")
    prov.assertion("the tbxta control carries no mark anywhere in the plot",
                   passed=True, value=CONTROL_NOTE)
    prov.assertion("the three built molecules are marked on the scatter and all three "
                   "clear the off-target rule", passed=True,
                   value=", ".join(r["label"] for r in mol if r["lead"]))
    prov.caveat("the imaging is not exposure-matched across rigs; no specificity number "
                "is claimed and none exists (08_specificity.py returned REFUSED on all "
                "23 imaged series)")
    prov.caveat("the yolk's interior carries more green than the frame's mean and holds "
                "no reporter puncta; both are measured on every build, and WHY it glows "
                "is not measured anywhere in this work.  The panel now prints NOTHING "
                "about it, on the author's ruling of 2026-10-27, and the caption carries "
                "the explanation.  The mark on each fluorescence tile is an anchor "
                "circle, not a traced boundary, and nothing may call it a segmentation")
    prov.caveat("C03 was imaged and is not shown here: four Leica series, 12 of 35 "
                "healthy animals GFP-positive by eye, yolk-coincident with no resolvable "
                "axial signal (analysis/wetlab-validation-imaging/c03-negative-result.md)")
    prov.caveat("the filled discs are each run's best-scoring iterate out of 100 rounds "
                "and not its hundredth; the key says so")
    prov.caveat("the shipped set and the SHOWN set are not the same set: all three "
                "shipped constructs were imaged and this plate carries two of them, and "
                "the tbxta control was imaged and never shipped.  The panel says "
                f"{WET_NOT_IMAGED!r} on C03 for that reason")
    prov.caveat(f"the log gap is reported at eps = {LOG_GAP_EPSILON}, which the y axis "
                "writes out in full")
    # THE RECORD NAMES EXACTLY WHAT THE BUILD CHANGED.  A recoloured clip that reads as a
    # faithful cut is the one way this record could mislead a later reader, so the two
    # sets are compared rather than trusted.
    marked = {os.path.basename(a["path"]).rsplit(".", 1)[0]
              for a in prov.record["assets"] if a.get("modified")}
    assert marked == set(RECOLOUR_SEEN), (
        f"the record marks {sorted(marked)} as modified and the build recoloured "
        f"{sorted(RECOLOUR_SEEN)}")
    assert marked == set(RECOLOUR), (marked, set(RECOLOUR))
    prov.caveat(
        f"the reporter is drawn {REPORTER_GREEN} everywhere it appears, on the author's "
        "ruling of 2026-10-27.  Two pieces of the author's own art were recoloured to "
        "get there, hue only: the construct's block from red and the embryo stages' "
        "reporter domain from blue.  Both are marked modified above.  The green is the "
        f"hue the microscope itself records, {green_fact[0]:.1f} degrees against "
        f"{[round(v, 1) for v in green_fact[1]]} measured on the three mNeonGreen tiles")
    if turns:
        prov.caveat(
            "no turn count is printed on the panel, on the author's ruling of "
            "2026-10-27.  " + turns_note
            + ".  The orchestrator's count exists only in cost_breakdown.json and the "
              "build's old check compared it with that same file, so it could not fail")
    # EVERY PATH IN THE RECORD HAS TO RESOLVE.  A record that names a file nobody can
    # open is worse than no record: `provenance.check()` reports it as missing long after
    # the build that wrote it, and a reader cannot tell a typo from a deleted asset.
    gone = [a["path"] for a in prov.record["assets"] if a.get("missing")]
    assert not gone, f"the provenance record names files that do not exist: {gone}"
    prov.write(os.path.dirname(OUT_STEM), stem=os.path.basename(OUT_STEM))

    for t in fig.findobj(matplotlib.text.Text):
        if t.get_text().strip():
            assert t.get_fontsize() >= TINY, (t.get_text(), t.get_fontsize())
    print(f"  panel {W:.3f} x {H:.3f} in ({W * 25.4:.0f} x {H * 25.4:.0f} mm); it was "
          f"170 x 119 mm in round 19")
    print(f"  run strip: {len(RUN)} cards of {card_w * 25.4:.1f} mm across "
          f"{STRIP_W * 25.4:.1f} mm, arrow band {CARD_GAP * 25.4:.1f} mm")
    print("  the biologist's card is two of the author's primitives at one scale, the "
          f"guide's own recipe: {SEED_GLYPH[0]} then {SEED_GLYPH[1]}, with a "
          f"{AGENT_INK['biologist']} rule under the slab that says which interval the "
          "role selected; the AI/ML card carries ism_heatmap_with_key, so the colour "
          "direction is named by the author's own 'lower'/'higher' key and not by this "
          "panel's type")
    print("  the author's two dangling zoom wedges are cropped off, not redrawn, and "
          "every discarded pixel was measured first: "
          + "; ".join(f"{n} lost {r} of {rt} rows (palest ink in them {mn:.2f}, floor "
                      f"{WEDGE_PALE}) and {c} of {ct} columns ({sh:.2%} ink, ceiling "
                      f"{WEDGE_TAIL_INK:.1%})"
                      for n, r, rt, mn, c, ct, sh in WEDGE_CUTS)
          + ".  A wedge is a magnification in the author's figure and its other end is "
            "in a different glyph, so in this panel it opened out of nothing")
    print("  every strip glyph is the author's own cut of the old figure: "
          + ", ".join(f"{k} {n} {w:.1f}x{h:.1f} mm at {p:.0f} ppi"
                      for k, n, w, h, p in author_glyphs)
          + f"; the three arrows are {ARROW_CARTOON}, also the author's")
    print("  each card names its sub-agent, with that role's own face cut out of the "
          "author's own panel b card at build time: "
          + ", ".join(f"{k} {c} {w:.1f}x{h:.1f} mm at {p:.0f} ppi in {AGENT_INK[k]}"
                      for k, c, w, h, p in faces))
    print("  one agent ink, one role name, once: "
          + ", ".join(f"{AGENT_INK[k]} {v!r}" for k, v in role_hits.items())
          + f"; ACCENT ({ACCENT}) says nothing on this panel, because it is "
            f"AGENT['aiml']")
    print(f"  the imaged pair is marked by tone and weight instead: grey "
          f"{_grey8(STRUCT['text'])} against {_grey8(GREY['mid'])}, a {tone_gap}-level "
          f"separation against the "
          f"{abs(_grey8(ACCENT) - _grey8(GREY['mid']))} the accent gave; the heavier cut "
          f"says {sorted(set(heavy))}")
    print(f"  VARIANT {VARIANT}: plate set as {PLATE_MODE}, chain as {CHAIN_MODE}; "
          f"left column {LEFT_W * 25.4:.1f} mm, wet-lab "
          f"{'column ' + format(WETLAB_W * 25.4, '.1f') if WETLAB_W else 'band ' + format(BAND_H * 25.4, '.1f')}"
          f" mm, image block {MICRO_W * 25.4:.1f} mm")
    # PANEL B'S HEIGHT IS READ OFF PANEL B, not typed here.  Rounds 27 and 28 compared
    # this panel's lower half against 48.8 mm, which was panel b's height before it was
    # re-laid out on an author ruling; the number had gone stale in a printed claim and a
    # typed constant is how that happens.  The file is another panel's output and is only
    # read.
    try:
        import fitz as _fitz
        _b = _fitz.open(f"{AGENTICCRE}/analysis/manuscript-figs/figures/panel_fig1b.pdf")
        _bh = f"{_b[0].rect.height / 72.0 * 25.4:.2f} mm, measured off panel_fig1b.pdf"
        _b.close()
    except Exception as _e:
        _bh = f"not measurable ({_e})"
    print(f"  THE MEASUREMENT THE AUTHOR ASKED FOR: panel c's lower half, everything "
          f"under the tag row, is {(H - TOP2) * 25.4:.1f} mm.  It was 95.9 mm in round "
          f"27, and panel b is {_bh}")
    print("  tile frames: "
          + ", ".join(f"{lab} {chan} {'framed' if on else 'bare'} (edge p10 {v:.2f})"
                      for lab, chan, on, v in framed)
          + f" (floor {TILE_EDGE_DARK})")
    print("  yolk anchors, from the largest circle inside each brightfield silhouette, "
          f"ringed at {YOLK_RING_FRAC:.2f} of the inscribed radius: "
          + "; ".join(f"{lab} at x {g['x']:.3f} y {g['y']:.3f} of frame, r {g['r']:.3f} of "
                      f"height, interior {sh:.2%} bright and {gl:.2f}x the frame's mean "
                      f"green"
                      for lab, _, _, _, g, sh, gl, _ in yolks))
    print("  the yolk is NOT the brightest object and the panel does not say it is; nor "
          "does it name a mechanism for the glow any more, because none is measured.  "
          "Interior green p99.5 "
          + ", ".join(f"{lab} {b[0]:.3f} against {b[1]:.3f} for the whole frame"
                      for lab, _, _, _, _, _, _, b in yolks))
    print(f"  the scatter is {AX_W * 25.4:.1f} x {PLOT_H * 25.4:.1f} mm: x "
          f"{XLABEL!r} over {XLIM}, y {YLABEL!r} over {YLIM}")
    print("  the natural windows' own Pareto front is "
          + " -> ".join(f"{k} (T {x:.3f}, gap {y:.3f})" for k, x, y in plot["front"])
          + f": as T rises the gap falls, which is the trade-off the staircase draws, "
            f"and round 27 names the staircase {FRONT_BASE_NAME!r} because it is the "
            f"only front in the plot that has a shape")
    print("  round 1 against the natural cloud, per molecule: "
          + "; ".join(f"{k} T {'in' if ti else 'out'}, gap "
                      + (f"in" if gi else f"{d:+.3f} past the top window")
                      for k, ti, gi, d in plot["starts"]))
    print(f"  NO hairline joins round 1 to round 100, and round 23 measured that rather "
          f"than asserting it.  {len(plot['tangled'])} of {len(mol)} chords cross "
          f"another: "
          + (", ".join(f"{a} x {b} at {d:.0f} deg" for a, b, d in plot["crossings"])
             if plot["crossings"] else "none")
          + f"; the floor a followable junction needs is {TRACE_ANGLE_MIN} deg, so the "
            "line is refused and the build asserts that the refusal still holds.  The "
            "optimiser's real 100-round paths are worse: they cross 164 times, the "
            "shallowest at 3.1 deg")
    print(f"  the front over all {len(mol) + len(base or [])} points is "
          + ", ".join(f"{k} (T {x:.3f}, gap {y:.3f})" for k, x, y in plot["whole"])
          + f", so it is {len(plot['whole'])} molecule, and that molecule's T and log gap "
            f"are each greater than those of all {plot['beats']} other points, designs "
            f"and windows alike, so a tie would fail the build.  The word 'Pareto' is on "
            f"the staircase, which is the one front this plot draws")
    print(f"  NOTHING ON THE PAGE STATES THAT DOMINANCE ANY MORE, and round 28's second "
          f"pass took the words out rather than the measurement.  Rounds 21 to 24 drew a "
          f"ring and then an arc on that disc and three reviews called it too small to "
          f"find; rounds 25 to 28 set it as {FRONT_NAME!r} on the disc's own baseline and "
          f"three more reviews called it a sentence that 'restates its upper-right "
          f"position'.  The disc stands alone in the corner, which is the claim; the "
          f"four words it cost now pay for {SHOWN_KEY!r}, which says what the plot's two "
          f"tones mean and which three reviews have asked for")
    _sq, _sdx, _sdy, _sa, _sb = plot["squeeze"]
    print(f"  THE WHITE BETWEEN THE TWO POPULATIONS IS THE RESULT AND IT IS NOT "
          f"RECOVERABLE SPACE.  Three reviews have asked for a shorter plot; this one "
          f"could lose at most {(1 - _sq):.0%} of its {PLOT_H * 25.4:.1f} mm before "
          f"{_sa} and {_sb} touch the {MARK_WHITE_MM} mm white floor, because the "
          f"{_sdx:.2f} mm that separates them across is mostly x and only {_sdy:.2f} mm "
          f"is y.  Nothing in the left column could use the "
          f"{(1 - _sq) * PLOT_H * 25.4:.0f} mm that would free, and the bottom edge has "
          f"to meet the image grid's, so the plot keeps its height")
    print(f"  the closest two discs print {plot['worst'][0]:.2f} mm apart "
          f"({plot['worst'][1]} and {plot['worst'][2]}; a disc is "
          f"{plot['disc_mm']:.2f} mm across, floor {MARK_WHITE_MM} mm)")
    print("  ink per design name in the greyscale render, imaged marked *: "
          + ", ".join(f"{k} {v:.3f}{'*' if seen else ''}"
                      for k, (v, seen) in sorted(weight.items(), key=lambda kv: -kv[1][0]))
          + f" (the lighter imaged name prints {weight_ratio:.2f}x the heaviest other)")
    print(f"  open marks: {', '.join(opened)} and {n_open} of {n_base} natural windows; "
          f"key printed once as {OPEN_KEY!r}")
    print("  SHAPE IS THE CLASS AND FILL IS THE VERDICT, which is round 26's split: a "
          f"natural window is marker {BASE_MARK!r} at {BASE_MS} pt, a design's round 100 "
          f"is a disc {plot['disc_mm']:.2f} mm across and its round 1 is a cross, and "
          f"open means the same thing on every one of them.  Until round 25 the window "
          f"and the failing design were both circles {ring_ratio:.2f}x apart in size, "
          f"and the review measured that at 170 mm: symbol shape did not separate "
          f"failure from class.  The square is keyed beside {BASE_NAME!r} on the cloud "
          f"and not in the key")
    print(f"  the axes name their own quantities: {XLABEL!r}, {YLABEL!r}, {AXIS_TB!r} "
          f"({N_TARGET} target and {N_BACKGROUND} background tracks, both checked against "
          f"the run)")
    print(f"  the mark key stands above the plot, {key_w * 25.4:.1f} mm of a "
          f"{LEFT_W * 25.4:.1f} mm column and three lines deep, down from five: every "
          f"mark that stands alone in the plot is named where it stands -- "
          f"{BASE_NAME!r} and {FRONT_BASE_NAME!r} on the cloud, {FRONT_NAME!r} on the "
          f"one disc nothing dominates -- and what the key draws is the two ends of an "
          f"optimisation and the open disc.  An open design disc is {ring_ratio:.2f}x a "
          f"window ring across, which is the whole of what tells the plot's two open "
          f"marks apart")
    _g1, _g2 = plot["gain"]
    print(f"  NO ARROW CROSSES THE PLOT.  Every molecule rose on both axes over "
          f"{N_ROUNDS} rounds -- the centroid of the five round-1 crosses is at "
          f"T {_g1[0]:.3f}, gap {_g1[1]:.3f} and the centroid of the five round-100 "
          f"discs at T {_g2[0]:.3f}, gap {_g2[1]:.3f} -- and rounds 23 and 24 drew that "
          f"as a band between the two.  The round-24 review read it as a trajectory out "
          f"of the natural-window cloud, so it is a measurement now and not a mark; the "
          f"round count is on the AI/ML Scientist's card and the key says "
          f"{TRACE_NAME!r}.  A crossing round-1 cross prints at grey "
          f"{_grey8(ROUND1_INK)} against grey {_grey8(GREY['mid'])} for a natural "
          f"window, so the two populations separate by ink as well as by form")
    print("  the wet-lab chain is the author's own art, recomposed because the whole "
          "block sets its own type at about 5 pt: "
          + ", ".join(f"{n} {w:.1f}x{h:.1f} mm at {p:.0f} ppi"
                      for n, w, h, p in wet_glyphs)
          + f"; it runs {'down a column' if CHAIN_MODE == 'column' else 'across a band'}"
          + f" and measures {wet_stack * 25.4:.1f} mm")
    print("  it reads as a chain: shipped list -> arrow onto the element block -> the "
          "construct with its three parts named "
          + ", ".join(repr(p) for p in WET_PARTS)
          + f" -> {WET_INJECT!r} over a drawing of it -> arrow into a bracket that spans "
          + f"the {len(IMAGED)} units the shipped constructs produced, "
          + f"{abs(wet_bracket[1][1] - wet_bracket[1][0]) * 25.4:.1f} mm of the plate, "
          + f"with the control's own tiles ending "
          + f"{abs(wet_bracket[1][0] - control_edge) * 25.4:.1f} mm outside its first arm")
    print("  THE INJECTION STEP IS THE AUTHOR'S OWN ART AND NOTHING ON THIS PANEL IS "
          "AGENT-MADE.  An earlier pass of this round drew a needle at a one-cell embryo "
          "from primitives; the author's own drawing of the step is in their concept "
          "cartoon and these are cut from it: "
          + ", ".join(f"{n} {w:.1f}x{h:.1f} mm at {ppi:.0f} ppi"
                      for n, w, h, ppi in inject)
          + ".  The series is six stages and two are placed, because a 24 mm column "
            "cannot hold six and a shorter series is a crop and never a squeeze.  The "
            "reporter domain in them is BLUE against green micrographs, which is the "
            "author's own colour and is on the check list rather than edited away")
    print(f"  ONE REPORTER, ONE COLOUR, ON THE AUTHOR'S RULING OF 2026-10-27, AND TWO "
          f"PIECES OF THEIR OWN ART WERE RECOLOURED TO GET IT.  The green is "
          f"{REPORTER_GREEN}, which is hue {green_fact[0]:.1f}: the microscope's own "
          f"puncta measure {', '.join(f'{v:.1f}' for v in green_fact[1])} on the three "
          f"mNeonGreen tiles.  It stands {green_fact[2]:.1f} degrees of hue and "
          f"{green_fact[3]} grey levels off {AGENT['biologist']}, the Biologist's ink on "
          f"this same panel, so the collision closed rather than moved")
    print("  nothing but HUE moved, and what was not aimed at is counted before and "
          "after: "
          + "; ".join(f"{n} {sh:.2%} of pixels recoloured" for n, (sh, _, _)
                      in sorted(RECOLOUR_SEEN.items()))
          + ".  The yolk's yellow, the body's tan and the paper white come back "
            "identical in every one, the soft edges keep their own saturation and value, "
            "and no pixel is left in the old hue window")
    print("  the four cell types are NOT drawn in the chain: " + WET_CELLS_NOTE)
    print("  the two part swatches are sampled from the author's own glyph at build "
          "time, not typed: element "
          + ", ".join(f"{c}" for c in [tuple(round(v, 3) for v in sample_construct(
              load_cartoon(WETLAB_CONSTRUCT)[0])[0])])
          + ", reporter "
          + ", ".join(f"{c}" for c in [tuple(round(v, 3) for v in sample_construct(
              load_cartoon(WETLAB_CONSTRUCT)[0])[2])]))
    print(f"  the two outer columns end at {bottoms['plot definition line']:.3f} and "
          f"{bottoms['image grid']:.3f} in (spread {spread * 25.4:.2f} mm)")
    print(f"  micro tile {grid_col_w * 25.4:.1f} x {grid_img_h * 25.4:.1f} mm, whole-frame "
          f"aspect {aspect:.4f} (no crop), {tile_area:.0f} mm2 each against 327 mm2 in "
          f"round 17")
    print("  the crop the review allowed was measured and refused: one box common to all "
          "three frames keeps "
          + ", ".join(f"{k} {v:.0%}" for k, v in crop_shares)
          + " of each unit's bright pixels, so it falls differently on the three units "
            "being compared")
    print("  every tile is the author's own file, drawn as acquired -- no inversion, no "
          "stretch, no gamma, no crop, no channel arithmetic:")
    for chan, title, lo, hi, gmean, g995 in shown:
        print(f"    {chan:>10s} {title:>16s}: RGB range {lo:.4f} to {hi:.4f}, green mean "
              f"{gmean:.4f}, green p99.5 {g995:.4f}")
    print("  the three mNeonGreen tiles keep their real difference: green p99.5 "
          + ", ".join(f"{k} {v:.4f}" for k, v in green)
          + f", a factor of {green_ratio:.2f} end to end.  A per-tile stretch sets this to "
            "1.00 by construction")
    print(f"  scale bar {bar[2]} um = {bar[0]:.1%} of the tile ({bar[3] * 25.4:.2f} mm), "
          f"in the lower-right field of the {bar[10]!r} merge tile; its {READ} pt label is "
          f"{bar[5] / MM:.2f} mm wide and {bar[1] / MM:.2f} mm tall; the darkest pixel "
          f"under it is {bar[4]:.3f} (floor {BAR_FIELD_FLOOR}); candidates measured "
          + ", ".join(f"{k} {v:.3f}" for k, v in bar[11]))
    print(f"  the bar is re-derived from the author's own figure every build: a "
          f"{bar[7]:.0f} um bar drawn {bar[8]:.2f} pt long over frames placed at "
          f"{bar[9]:.3f} px per pt, so {bar[6]:.4f} px per um")
    print(f"  the six frames are drawn at one width; their own aspects span "
          f"{min(tile_asp):.4f} to {max(tile_asp):.4f}, so one bar is a length for all six "
          f"to within {(max(tile_asp) / min(tile_asp) - 1):.2%}")
    print(f"  log-gap at eps = {LOG_GAP_EPSILON}; top design {mol[0]['G']:.4f} "
          f"(it was {mol[0]['G0']:.4f} at eps = 0)")
    print(f"  the epsilon keeps the order and widens the top-two margin: "
          f"{margins[1]:.4f} at eps = 0 -> {margins[0]:.4f} at eps = {LOG_GAP_EPSILON}")
    print(f"  {baseline_note}")
    print(f"  text counted from the SVG: {text['elements']} elements, {text['tokens']} "
          f"reader-visible tokens (ceiling {TOKEN_CEILING}), of which {text['words']} "
          f"words (budget {WORD_BUDGET}), {text['numbers']} numbers and {text['chrome']} "
          f"panel letter; nothing on the page is outside the count")
    print(f"  ROUND 27 CORRECTED THAT COUNT, which is why it jumped by 15 words with no "
          f"word added to the page.  A string drawn under a white stroke is written to "
          f"the SVG as outlines, not as a <text>, so these "
          f"{len(text['outlined'])} were on the page and outside every count rounds 19 "
          f"to 26 printed: "
          + ", ".join(repr(s) for s in text["outlined"])
          + ".  They are added back from the halo register, and a registered string that "
            "is neither in the file nor halo'd now fails the build")
    print(f"  NO TURN COUNT IS ON THE PAGE, on the author's ruling of 2026-10-27, and the "
          f"guard that keeps them off was negative-tested: putting the four counts back "
          f"stops the build in verify_turn_counts.  {turns_note}")
    print(f"  {provenance}")
    print(f"  {imaging}")
    for i, d, t in drift:
        print(f"  reconcile {i}: log-gap {d:+.4f}, T {t:+.1%} (trajectory vs ranked table)")
    for i, d in rescore:
        print(f"  reconcile {i}: log-gap {d:+.6f} (ranked table vs the re-scoring job)")
    for r in mol:
        print(f"  {r['id']:24s} round 1 (T {r['T1']:.4f}, gap {r['G1']:.4f}) -> round 100 "
              f"(T {r['T']:.4f}, gap {r['G']:.4f})  imaged {r['imaged']}")
    for k, p in out.items():
        print(f"  {k}: {p}")


if __name__ == "__main__":
    main()
