#!/usr/bin/env python
"""Figure 2, panel a -- CRE-DesignBench: 34 expert-authored tasks, 9 strata.

TWO COLUMNS OF ROWS, AND WHY ROUND 10 STOPPED MOVING THE LEGEND
---------------------------------------------------------------
Rounds 1 to 7 laid the nine strata into three blocks of three. Each block solved its own
dot origin from its own widest stratum name, so the panel carried THREE left edges, set
its type at 6 pt, and asked a reader comparing lineage with cross-species with specificity
to scan 170 mm holding three baselines. Rounds 8 and 9 stacked all nine on ONE dot origin
at ONE pitch, which made the comparison a single vertical scan and took the type to 8 pt.

THE ONE-COLUMN FORM COULD NOT SPEND THE WIDTH, AND FOUR REVIEWS RUNNING SAID SO. The
longest stratum holds 6 tasks, so the lattice was 31 mm wide and the matrix stopped halfway
across a 170 mm panel. Rounds 2 to 6 each moved the KEY to a different side of that hole --
right margin, under the matrix, two columns flush right, two lines across the measure, one
column beside the matrix -- and the review named a real defect in every one, ending with
`the right-hand legend occupies about 45 per cent of the panel width for six keys and two
headings, while the task matrix it explains occupies about 20`. Rounds 7 to 9 put the key
in one frameless row along the foot, where it spends no width at all, and the finding
survived unchanged: about 40 per cent of the canvas is paper, and the matrix is 33 mm of a
170 mm panel.

THE ARITHMETIC THAT SAYS WHY, re-derived by `check_width_options` on every build rather
than quoted. A row of marks must group before a column of them (`check_binding`), so every
millimetre of white between two marks buys BIND_MIN millimetres of white between two rows,
on every row below it. Stacked nine deep that exchange rate is about 2 mm of panel height
per millimetre of lattice: filling the measure needs a 23 mm pitch and a panel over 250 mm
tall, and even at the tightest white any gap can buy, nine rows at this mark box stand
75.7 mm against a 75 mm ceiling. The pitch was never the thing that could move. THE ROW
COUNT WAS.

ROUND 10 SETS THE NINE STRATA IN TWO COLUMNS OF ROWS, five and four. The exchange rate
halves, the MEASURE binds instead of the ceiling, and the panel's own numbers move
together: the matrix spans 100 per cent of the measure against 49, the pitch goes from
5.5 mm to 6.8, the mark from 3.5 mm to 3.8, and the panel from 74.6 mm to 60.9 -- which
Figure 2 needs, because its three panels summed past a 225 mm page. What it costs is named
in three places rather than hidden: a second left edge, the count header's total (there are
two count columns now, and `n = 34` over either one would claim the five rows beside it sum
to 34), and a comparison across all nine strata that crosses a gutter. The order still
reads down the first column and on down the second, and `check_blocks` asserts that the
blocks are slices of it.

ROUND 7 PUT THE KEY WHERE IT SPENDS NO WIDTH AT ALL: one frameless row along the foot,
which is what the brief asked for from the start. Six keys on one line, `Verdict` and
`Action` for governing phrases, 6 pt. It costs 9.3 mm of height, ROW_WHITE_RATIO and
BOTTOM_PAD give 1.8 mm of that back, and `check_height` holds the ceiling.

ROUND 8 PAYS FOR THE TYPE ON THAT ROW BY TAKING THE SIX COUNTS OFF IT. The review of round
7 read the foot of the panel as a reader of the printed page does: the explanation of the
symbols sets at about 6 pt on a 170 mm sheet. `feasible (18)` and its five neighbours are
26 of the line's 104 characters, and every one of those numbers is countable off the
lattice above, where one mark is one task. Without them the line sets at 7 pt and ends
9.1 mm inside the margin; with them 7 pt overruns the margin by 12.9 mm. The six totals
move to the caption, where they are attributed, and `check_legend_row` refuses a digit on
the line. The count column's header takes the one number that was NOT countable without
adding nine numerals in the head: it reads `n = 34`.

IT IS NOT ROUND 5 AGAIN, and the difference is measurable rather than stylistic. Round 5
set TWO lines under the matrix and chose their type size so that the verdict line would
reach across the measure, because `SPAN_MIN` required it to. Round 8 sets ONE line and
asserts only that it fits (`check_one_line_fits`); its 94 per cent of the measure is what
78 characters of verdict name come to at 7 pt, and `block_spans` reports that number
without holding a floor under it. The strip is 5.3 mm of ink instead
of 13.8, and no assertion anywhere now rewards making the key bigger. None of it filled
the hole beside the rows, because the hole was never the legend's: round 10 filled it by
cutting the row stack in two, and the legend line is the one part of the panel that did
not move.

WHOSE VERDICT THE MARK SHOWS, AND WHAT `feasible` DOES NOT MEAN
---------------------------------------------------------------
The mark encodes `runs-run4b.json -> conclusion.verdict`, which the agent wrote about its
own run. Eighteen of the 34 are feasible, so eighteen full green discs are the loudest
thing on the panel, and a reader who takes them for eighteen checked successes has read the
panel wrong.

Round 1's title said `the agent recorded a design for 18 of 34 tasks`. The independent
review read it as a success rate, which is the one reading the attribution was there to
stop: a `feasible` verdict is the agent's own claim, and the panel offers no evidence that
a design was delivered. The headline number is gone. The title now states what the
benchmark IS and nothing else, and the governing phrase over the key says `Agent verdict`
at the point where a reader decodes a green disc.

Round 2's title also named the sort key, in nine words along the top edge. The sorted dots
show the order without being told, the caption states it in the same words, and a title is
for the finding rather than for the rendering, so round 3 cut the clause.

Three of the eighteen say in their own words that the target was out of range: F3 records
that `5 dpf is larval, not adult`, S5 that the literal `zero expression in ANY other cell
type` is unreachable, N1 that there is `no dedicated osteoblast / endochondral-bone head`.
All three produced sequences, which is what `feasible` records, and the panel draws them
like the other fifteen. `check_self_limited` asserts the three phrases against the runs
file, and the caption has to name them.

COLOUR CARRIES THE VERDICT, AND THREE SHAPES CARRY WHAT COLOUR CANNOT
---------------------------------------------------------------------
Every mark draws at ONE size, inside the disc's own box:

    feasible             filled disc                      green
    resolution-limited   filled disc                      sky
    label unresolved     filled triangle                  amber
    biology impossible   filled diamond                   vermillion
    no verdict           dashed open ring, no fill        grey

`check_marks` renders the five at 600 dpi and asserts the INK EXTENT of each, so no mark is
a smaller amount of anything than its neighbour.

ROUNDS 1 TO 4 ALSO CUT A CHORD OFF THE SKY DISC and round 5 took it out. The brief names
colour as the channel -- `dot colour = the agent's own verdict` -- and the cut was added on
top of it so that the two largest categories would separate in greyscale as well. The
independent review of round 4 reported every one of the eleven as having `its upper-right
edge clipped` and said the clipping looks accidental at print size. Eleven marks that read
as a rendering fault cost more than the channel is worth. Three earlier cuts had already
failed, each in its own way, and the measurements are kept so no round re-draws any of
them: a white bar across a filled disc is the no-entry sign; a white slot sealed inside the
disc is a COUNTER, and at 170 mm the mark read as a white `1` in a coloured roundel; a V cut
from the rim is a disc minus a sector, which is the pie glyph, on the mark that carries 11
of the 34 tasks.

WHAT THE CUT WAS PAYING FOR, AND WHAT IS LEFT. Measured CIE L*: feasible 57.7, biology
impossible 54.2, no verdict 49.6, resolution-limited 69.8, label unresolved 70.6. Sky
against amber is 0.8 apart and green against vermillion 3.5, so for a greyscale or
protanopic reader those two pairs are separated by SHAPE and by nothing else: the triangle
against the disc, and the diamond against the disc. Green against sky is 12.1 apart, which
is 32 levels of printed grey over the mark box, and that pair now has only the colour.
`check_marks` holds it at MARK_SEP_MIN and prints it on every build, so if a palette change
ever closes it the build stops. The two PALEST marks are `label unresolved` and
`no verdict`, and `check_marks` asserts their lightness as well, because two marks that
pale converging would leave the dash doing the whole job.

ROUND 6 TOOK THE ANNULUS OFF `label unresolved`. Rounds 1 to 5 drew it as a heavy amber
ring, and the review named the cost: an open ring then carried BOTH axes -- a verdict on
two rows, an action on the three declines -- so a reader told the two meanings apart by
ring diameter and by colour. A filled amber DISC, which is what the review asked for, is
not available: amber and sky sit 0.8 CIE L* apart, two filled discs in those colours
differ by about 2 levels of printed grey, and `check_marks` fires. The triangle is the one
silhouette left that no other mark can be mistaken for. Its lower corners stand at
sqrt(2) * r, outside the decline ring's path, so `check_ring_clear` now measures only the
shapes the ring LANDS on and fires the day a decline records this verdict.

THE RING IS A SECOND AXIS, AND THAT IS WHY IT IS NOT A SIXTH COLOUR
-------------------------------------------------------------------
On three of the 34 tasks the agent WITHHELD a design. A thin open ring marks them, and the
key reads `declined (3)` under its own governing phrase, `Agent action`.

What the agent DID and what it WROTE are different questions, and they disagree on one
task. F2 and S1 declined and recorded `biology_impossible`. X2 declined and recorded
`resolution_limited`: the only supported mouse oracle scores no pancreatic beta cell, so the
gap is in the instrument and not in the biology, and the agent said so. A colour can hold
one of the two questions.

Rounds 1 to 6 printed `declined` on the vermillion diamond, where it named the ACTION with a
mark that encodes the VERDICT. The key then counted two, the panel carried three, and the
third was a ringed sky disc in the cross-species row with no key a reader could reach it by.
The word sits on the ring, the diamond takes the verdict's own name, and the two counts on
the key are 3 and 2 -- different numbers, which is the cheapest possible statement that they
are different questions. `check_declined` asserts the containment that makes both true, and
`legend_keys` asserts that no verdict key takes the word back.

TWO GOVERNING PHRASES, AND AN EMPTY RING. Four forms have been drawn for the action key and
every one came back with a finding, all of them the same finding: from the key alone a
reader cannot tell what the ring DOES.

    empty ring               cannot tell it goes on top of anything
    empty ring + four words  the panel's most expensive four tokens
    ring round a diamond     reads as ONE composite symbol for `declined`; a reader who
                             learns it hunts ringed diamonds and misses the ringed sky disc
    ring round a grey blank  grey is a colour no declined task has, so the key invents a
                             sixth verdict to explain the fifth

Two consecutive independent reviews then asked for the empty ring, which is also what the
brief specifies: `mark them with a thin open ring and nothing else; the caption names them`.
The ring in the key is empty, its words are `declined (3)`, and the explaining is the
caption's job, where the brief put it and where this script prints it under MAY NOT BE CUT.

What makes the empty ring correct rather than merely agreed is the DATA. The three declines
carry two different verdicts, so no interior is true of all three; `check_ring_key` asserts
that, and it can fail, because `check_declined` permits three declines that all record one
non-impossible verdict. If the data ever says so, the key should draw that verdict inside
its ring. `legend_keys` still refuses the word `declined` to any verdict.

A RING, AND NOT THE CORNER BRACKETS ROUNDS 1 TO 7 DREW. The brackets were four disconnected
arms in a pale grey, and the independent review read them as the selection handles of a
drawing program rather than as an annotation. The spec asked for a thin open ring from the
start. The one argument against it -- that `label unresolved` was itself an open ring, so a
ringed mark could read as two verdicts laid on one task -- was answered until round 5 by
WHITE and by WEIGHT, and is now answered by the data vocabulary: that verdict is a filled
triangle and the open ring belongs to the action and to nothing else. The ring still stands
RING_PAD outside the mark box with 0.4 mm of page between the two inks
(`check_ring_clear`), and it is grey where every verdict is a hue. A closed path also
prints where four 0.3 mm arms break up, which is what an uncoated press does to the panel's
one honesty annotation.

Tone cannot do that job alone. The five marks print 118, 130, 139, 171 and 173, so a stroke
20 levels clear of all of them would have to print above 193, within 62 of the page, where a
hairline stops being a line. The ring separates from the two solid dark marks by TONE
(STRUCT["faint"] prints 163, 33 levels off the diamond) and from the three light ones by
WHITE, and the white is measured on every shape rather than assumed from the diamond.

WHERE THE SPECIES CENSUS WENT
-----------------------------
Species is perfectly nested inside stratum: every non-zebrafish task sits in the
cross-species stratum, and that stratum holds no zebrafish task (`check_nesting`). A species
colour would spend the whole colour budget restating a row label, so the row label carries
the census instead -- `cross-species (3 human, 1 mouse)`, built from the data by
`species_census` and never typed in. Round 1 left the census in the caption alone, and the
review could not see from the panel that the benchmark crosses three species.

WHAT EACH ROW PRINTS, AND WHAT IT STOPPED PRINTING
--------------------------------------------------
Rows run by the fraction of the stratum the agent called feasible, descending; ties break on
n, then on the letter. Rounds 3 to 7 PRINTED that fraction on every row, between the name
and the marks, because an order that claims a key owes the reader the key.

Nine printed fractions is nine tokens stating what the row already draws. The numerator is
the green discs, which a reader counts without reading anything, and the denominator is now
printed at the end of the row, where the spec asked for it. The fraction is the quotient of
two things already on the row, so it is the encoding to drop: the caption names the sort key
once, in words, and the row carries the two numbers it is computed from.

The count sets BETWEEN THE NAME AND THE LATTICE, in a column every row of its block
shares, in the SAME ink as the stratum name, and the lattice carries glyphs and nothing
else. The ink was a chrome grey through round 2 and the review could not read it; a
denominator that varies from 2 to 6 is the number that stops a reader reading nine rows as
nine proportions, so it is data and it prints like data.

WHERE IT SITS, AND WHY NEITHER COLUMN WAS THE ANSWER. Rounds 8 and 9 set the count in a
fixed column at the end of a lattice every row of the block shared, which is what a table
does. Round 10 measured what that costs in two blocks: the left block's lattice is six
columns wide and only one of its five strata fills it, so `objective/oracle` ran three
marks, 24 mm of paper and then its 3, while the gutter to the next block's name was 15 --
a count bound less tightly to its own row than the next block's name was bound to the
count. Round 10 answered by putting the count IN FRONT of the marks, which bought the
binding by reversing the reading order the brief, the caption and this round's mandate all
ask for. ROUND 11 TAKES NEITHER COLUMN: the count follows the row's OWN last mark, at one
fixed white, so it travels with what it counts and the paper a short row leaves falls
BEYOND it, where it adds to the gutter instead of standing between a row and its
denominator. `check_count_binds` measures both whites from the drawn positions, and the
two count headers go with the column, taking 0.6 mm of panel height with them.

NO EMPTY LATTICE COLUMN. Rounds 4 to 7 left one column blank between a row's ranks and the
answers that are not ranks, to stop a best-first ramp reading the diamond as its row's worst
result. On three rows of a nine-row lattice that gap now reads as a MISSING TASK, which is
the review's finding and is the worse error of the two: a hole on a shared lattice is a
measurement that failed. The tasks pack from the left edge, and the rank/not-rank split
moves entirely into the CAPTION, which says in words that the last two are answers and not
lesser grades. The key cannot carry it: on one line the five verdicts run in the loader's
order and the only break on that line is the one between the two axes.

GEOMETRY
--------
Absolute inches from the top-left. The dot pitch is SOLVED -- the widest the measure can
pay for, capped by the widest the height ceiling allows, and the build prints which of the
two bound it. Every other horizontal is derived from the measured type, and every vertical
is a multiple of the white between two marks, so the panel height is a sum of its rows and
nothing is measured off a render.
"""
import os
#: The harness resolves its own location, so a build run from a git worktree reads
#: that worktree's assets and writes that worktree's figures. Before 2026-10-30 these
#: were absolute paths into the main checkout, so every worktree build silently wrote
#: into it and `assemble.py` could compose a panel another branch had just rebuilt.
_HERE = os.path.dirname(os.path.abspath(__file__))      # .../manuscript-figs/harness
_MFIGS = os.path.dirname(_HERE)                         # .../manuscript-figs
import sys
sys.path.insert(0, _HERE)

import collections
import itertools

import matplotlib; matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Polygon

from agstyle import (apply, ax_at, width_in, save_all, panel_letter,
                     GREY, STRUCT, OUTCOME, NAME, EMPH_CHAIN,
                     PANEL_LETTER_PT)
from fig2data import (load_runs, tier_by_outcome, TIER_NAME, VERDICT_ORDER,
                      VERDICT_LABEL, RUNS as RUNS_JSON)

apply()

OUT = os.path.join(_MFIGS, "figures/panel_fig2a")

# --------------------------------------------------------------------------------------
# Geometry, in inches.  Horizontals run from the left margin; verticals from the top.
# --------------------------------------------------------------------------------------

W = width_in("full")                 # 6.693 in = 170 mm
MARGIN = 0.09

#: Everything a reader must read on this panel, in points. The house floor is 6 pt and
#: rounds 1 to 7 set every row label, count and key there. The review asked for 7 to 8 pt
#: at 170 mm twice: round 2 answered with 7, round 3 with 8. Nothing on this panel is now
#: smaller than the title, and the title keeps its distinction by WEIGHT -- it is the only
#: line set in `EMPH_CHAIN` at the top of the panel -- rather than by being a point larger
#: than the nine labels under it.
#:
#: It is a LOCAL size and not agstyle's SMALL, because panels b and c are dense item
#: matrices that cannot afford it. `main` asserts it against the floor.
#:
#: Round 4 took it to 9 to spend the right-hand canvas, and round 5 took it back to 8 when
#: the key left that canvas. Three sizes then carried three jobs: the title at TITLE_PT,
#: the nine row labels at ROW_PT, the key at KEY_PT.
#:
#: THE AUTHOR'S RULING OF 2026-11-08 REPLACES THAT LADDER WITH TWO SIZES. Their
#: hand-tightened Figure 1 sets 8 pt for a panel letter and for a header, and 6 pt for
#: everything else, with no 7 pt and no 9 pt anywhere in the paper. A row label and a key
#: are neither a letter nor a header, so both come to 6 pt and the step between them goes
#: with the ladder that held it. The title keeps 8 pt because it IS the header, and `main`
#: hides it so the composer can set it beside the letter.
ROW_PT = 6.0
#: The title and the panel letter share one baseline and one size, so the title is told from
#: the nine labels under it by SIZE as well as by weight.
TITLE_PT = PANEL_LETTER_PT
#: The key. It names the categories the marks encode, so it is not chrome and it is not set
#: in a chrome ink -- but it is read ONCE, where a row label is read nine times, so it sets
#: a step under the data it explains (`check_legend_row`).
#:
#: ROUND 7 SET IT AT THE 6 PT FLOOR, because the five verdict names AND THEIR COUNTS are
#: 91 characters the loader owns, and one line carrying them, two governing phrases and six
#: glyphs measured 6.21 in of a 6.51 in measure. At 7 pt that line did not fit at all. The
#: review of that render read the result the way a reader of the printed page does: `the
#: layout ... compress[es] the essential legend to about 6-point type at print size`, and
#: asked for 7 pt, for tighter whites, and -- if those did not pay for it -- for the
#: parenthetical totals to move into the caption.
#:
#: ROUND 8 TAKES THE THIRD OPTION AND SPENDS IT ON THE FIRST. The six counts are 26 of the
#: line's 104 characters and every one of them is a number a reader can count off the
#: lattice above, where one mark is one task; the caption states all six under attribution.
#: Measured on the panel's own type: with the counts the line ends at 6.388 in at 6 pt and
#: 7.110 at 7, which is 12.9 mm PAST the margin; without them it ends at 5.651 at 6 pt and
#: 6.243 at 7, inside the 6.603 in margin by 9.1 mm. `check_one_line_fits` re-derives it.
#:
#: THE WHITES DID NOT PAY FOR IT, and the review's other proposal was that they should.
#: They are 0.86 in of the line and they carry the grouping it is read by
#: (`check_legend_row`); cutting every one of them by a third saves 0.29 in, which is half
#: a point of type, and leaves `Verdict` no closer to the discs it governs than two keys
#: are to each other.
#:
#: 7 pt against 8 pt rows is the step a legend owes the data it explains, and it is a step a
#: reader can see; 7.5 would fit the measure and would not.
#:
#: ROUND 9 WAS ASKED FOR 8 PT AND THE MEASURE REFUSES IT, with the review's own major
#: finding on the line or without it. `legend_price` sets the line at 8 pt on every build:
#: it ends 10.4 mm past the margin carrying `Agent verdict`, and 2.0 mm past it carrying
#: `Verdict`. There is no version of this line that sets at 8 pt, and 8 pt would also put
#: the key AT the size of the data it explains, which `check_legend_row` refuses. 7.5 pt
#: overruns by 3.1. 7 pt is a point over the house floor, and it is what the line
#: measures at.
#:
#: IT IS ALSO THE FIGURE'S OWN SIZE, which the review could not see from one panel: panel
#: b sets its fifteen row labels at `SMALL + 1` = 7 pt and its footnotes at 7, and panel c
#: sets its gate labels at 7. This key is already the size of the DATA labels on the two
#: panels beneath it; at 8 pt the chrome of panel a would outsize them.
#:
#: The one arrangement that would buy the point is a SECOND LINE, which costs 5.3 mm of a
#: panel standing at 74.6 of its 75 mm ceiling, and which the brief and two reviews all
#: ask against.
#:
#: THE AUTHOR'S RULING OF 2026-11-08 SETTLES IT AT 6 PT. Seven points is not a size the
#: paper uses any more, and the rows came to 6 with it, so the key no longer sets a step
#: under the data it explains. It sets at the data's own size, which is the one size this
#: figure now has below the header. The line gets shorter rather than longer, so
#: `check_one_line_fits` has more margin than it had at 7 pt, not less.
KEY_PT = 6.0
TYPE_FLOOR_PT = 6.0

#: The mark box: every glyph is drawn inside it. Round 3 took it from 0.130 to 0.140 in,
#: which the row pitch absorbs: the white between two rows went the other way by the same
#: amount, so the nine rows are the height they were and the mark is 8 per cent wider. The
#: review asked for a larger task display, and the reason to want one is that the shape
#: vocabulary -- a triangle against a disc, a diamond against a disc -- is this
#: panel's only channel in greyscale.
#: Round 4 took it from 0.140 to 0.155, in step with the type, and round 5 back to 0.138
#: when the type went back to 8 pt.
#:
#: ROUND 10 TAKES IT TO 0.150 -- 3.8 mm on the printed page -- and the LEGEND LINE is what
#: stops it there. Each of the six keys draws one of these boxes, so a thousandth of an inch
#: of mark is six thousandths of legend line, and `check_one_line_fits` has 2.8 mm of margin
#: left at this size. The review has twice asked for a larger task display, and the reason
#: to want one is that the shape vocabulary -- a triangle against a disc, a diamond against
#: a disc -- is this panel's only channel in greyscale. `legend_price` prices the next point.
DOT_D = 0.150
MARK_HALF = DOT_D / 2
#: THE MATRIX IS SET IN THIS MANY COLUMNS OF STRATUM ROWS, and this is the round-10 form
#: change. Nine rows in ONE column leave the lattice 31 mm wide on a 170 mm panel, because
#: the widest stratum holds six tasks and six marks are six marks whatever the measure is.
#: Three independent reviews running reported the consequence -- about 40 per cent of the
#: canvas is paper -- and rounds 7, 8 and 9 each answered by moving the legend, which is not
#: where the paper was.
#:
#: WHY THE ONE-COLUMN FORM COULD NOT SPEND THE WIDTH, in one line of arithmetic that
#: `check_width_options` now re-derives on every build. A row of marks must group before a
#: column of them (`check_binding`), so every millimetre of white between two marks buys
#: BIND_MIN millimetres of white between two rows, on every row below it. With nine rows
#: stacked the exchange rate is about two millimetres of panel height per millimetre of
#: lattice width: filling the measure needs a 23 mm pitch and a 262 mm panel, against a
#: 75 mm ceiling. The pitch was not the thing that could move. The ROW COUNT was.
#:
#: Two columns of five and four rows halve that exchange rate and let the measure bind
#: instead of the ceiling: the matrix now spans the full width, the pitch rises from 5.5 mm
#: to about 7 mm, and the panel comes down from 74.6 mm to about 62. Rounds 1 to 7 set
#: THREE blocks and the cost was real -- three left edges, 6 pt type, and a reader holding
#: three baselines across 170 mm. Two blocks carry two left edges and keep the 8 pt type,
#: and the nine rows still read in one order: down the left column, then down the right
#: (`check_blocks`).
#:
#: WHAT IT COSTS, named rather than hidden. The count column is now two count columns, so
#: the header that read `n = 34` reads `n` over each of them and the title carries the
#: total. A reader who wants to check the nine row counts against the 34 adds them up, as
#: they did before round 8.
ROW_BLOCKS = 2
#: Block to block, as a multiple of the white between two marks. It is the largest
#: horizontal white in the matrix by a wide margin (`check_gutter`), because it carries the
#: largest grouping boundary on the page: two blocks of rows that must not read as one
#: nine-column row. The solved gap spends the measure at exactly this ratio; if the HEIGHT
#: ceiling binds first the leftover widens the gutter instead, up to BLOCK_GUTTER_MAX.
#:
#: ROUND 10 RENDERED IT AT 4.0 AND THE RENDER SAID NO. The boundary the gutter carries is
#: between a block's COUNT, which is type, and the next block's NAME, which is type: at
#: 4.0 that white measured 12.6 mm against the 5.1 mm from a name to its own first mark,
#: and the first row read as `objective/oracle ... 3  no-atlas tissue ... 2` -- one row of
#: two strata. At 5.0 it is 15.2 mm, three times the widest white inside a row, and it
#: costs the pitch 0.13 mm.
BLOCK_GUTTER_RATIO = 5.0
BLOCK_GUTTER_MIN, BLOCK_GUTTER_MAX = 3.0, 9.0
#: Stratum name -> the first mark box, as a multiple of the white between two marks. Over
#: one, so the name is not read as the row's first mark; well under the gutter to the key.
LABEL_GAP_RATIO = 1.60
#: The count -> the lattice, same unit. The count is the one piece of type inside the row
#: band, and it has to break off the lattice by more than the lattice's own white or it
#: reads as another mark.
COUNT_GAP_RATIO = 1.60
#: WHERE THE COUNT SITS, AND IT IS NO LONGER A COLUMN. Three sources ask for one order and
#: they agree: the brief says `Row label left, dots, n right`, the caption this script
#: prints says `the number at the row's end is the tasks in that stratum`, and the mandate
#: for this round says to move the count out to follow the dots.
#:
#: ROUNDS 8 AND 9 SET A FIXED COUNT COLUMN AT THE END OF THE LATTICE, which is what a table
#: does and which one column of rows can afford. ROUND 10 MOVED IT IN FRONT OF THE MARKS,
#: because two blocks cannot: the left block's lattice is six columns wide and only one of
#: its five strata fills it, so `objective/oracle` ran three marks, then 24 mm of paper,
#: then its 3, while the gutter to the next block's name was 15 -- a count bound less
#: tightly to its own row than the next block's name was bound to the count. That bought
#: the binding by reversing the brief's reading order, and the review of round 10 named it.
#:
#: ROUND 11 TAKES THE OPTION NEITHER ROUND TRIED: the count follows the row's OWN last
#: mark, COUNT_GAP_RATIO whites after it, so it travels with the marks it counts. The
#: paper a short row leaves then falls BEYOND the count, where it adds to the gutter
#: instead of standing between a row and its own denominator. Both readings come out
#: right: the order is the brief's, and the binding is tighter than any fixed column made
#: it -- 4.8 mm to its own marks against 15 mm or more to the nearest ink of the next
#: block, measured from the drawn positions by `check_count_binds` on every build.
#:
#: WHAT IT COSTS IS THE COLUMN, AND WITH THE COLUMN THE HEADER. Nine counts no longer line
#: up under one `n`, so the two headers go. A numeral standing immediately after the marks
#: it counts is not a stray digit -- which is what rounds 1 to 10 reserved HEAD_CAP of
#: panel height to prevent -- and the caption names it in the same words it already used.
#: The height that ink was holding goes back into the title's clearance.
COUNT_AT_ROW_END = True
#: ROUND 12 TAKES THE NUMERAL OFF THE ROW ALTOGETHER, on the author's comment of
#: 2026-10-22: `number of tasks is not that important`. The lattice draws ONE MARK PER
#: TASK, so a row of five marks states five without a numeral, and the longest row holds
#: six. The comment was written on the bar chart this panel replaced, whose x axis was the
#: task count; the nine numerals were the last of that axis left on the page. The caption
#: keeps the per-verdict totals, which are the counts a reader cannot take off the lattice
#: by looking.
#:
#: Every width that carried a count collapses when this is False: `block_width` drops the
#: count gap and the numeral, `draw_rows` draws no numeral, and `check_count_binds` has
#: nothing to measure. `GAP_MAX_RATIO` is what stops the freed width becoming white.
SHOW_ROW_COUNTS = False
#: The count gap as the width solver sees it. Zero when no count is drawn.
COUNT_GAP_EFF = COUNT_GAP_RATIO if SHOW_ROW_COUNTS else 0.0
#: THE CEILING ON THE WHITE BETWEEN TWO MARKS, as a multiple of the mark box. Rounds 10 and
#: 11 let the measure set that white, which was right while the measure was the scarce
#: thing. It stopped being scarce twice over: the author's type ruling took the nine names
#: from 8 pt to 6, and their comment took the nine counts off the rows. The division then
#: returned 0.149 in of white against a 0.150 in mark -- a lattice of holes -- and five
#: rows of it stood the panel at 64.9 mm against the 58.1 the author accepted.
#:
#: 0.80 is near the ratio the accepted render measured at (0.118 against 0.150), so the
#: lattice keeps the rhythm the author approved and the freed width goes elsewhere.
#:
#: IT IS ALSO THE SECOND HALF OF THE ROUND-12 REVIEW'S FIX. Every white down this panel is
#: a multiple of the gap, so the gap is the one knob that tightens the rows; 0.80 takes the
#: white between two rows from 4.37 mm to 4.11 and the whole panel's largest internal white
#: from 5.03 to 4.11, which is what lets the 5.6 mm between the two panels read as the
#: larger boundary. It cannot go much below 0.72: `check_binding_drawn` needs 0.35 gaps of
#: white per ring overhang, and under that the two declines that share a lattice column
#: bind down the column before they bind along the row.
GAP_MAX_RATIO = 0.80
#: WHERE THE FREED WIDTH GOES, and why it is not the gutter. Capping the gap with the
#: counts gone leaves 42 mm the lattice will not take, and `check_gutter` refuses to put
#: more than BLOCK_GUTTER_MAX whites between two blocks, because a gutter wide enough to
#: swallow it stops being a boundary and becomes a hole.
#:
#: CONGRUENT BLOCKS SPEND IT ON THE GRID ITSELF. Both label columns set to the widest
#: stratum name on the panel, so the two blocks are ONE grid translated: column k sits at
#: the same offset inside each, and a reader comparing `lineage` with `plain` reads across
#: one lattice rather than two. `congruent_price` priced this in round 10 and refused it,
#: for a reason that was true then and is not now: it paid for the second label column out
#: of the GAP, and the gap is what the gutter is a multiple of. The gap is capped now, so
#: the second label column is paid out of width that would otherwise be paper.
CONGRUENT_BLOCKS = True
#: The panel's vertical rhythm, as the quantity a reader judges: WHITE. The white between
#: two rows is this multiple of the white between two marks. Over one, so a row groups and
#: reads left to right before the eye steps down.
#:
#: Round 3 took it from 1.55 to 1.40 and spent the 0.108 in on the mark box, so the row
#: pitch is unchanged and the glyph inside it is larger. `check_binding` holds the floor,
#: on a ringed mark as well as a bare one.
#:
#: ROUND 7 TOOK IT TO 1.35, AND THAT IS WHAT PAID FOR THE LEGEND ROW. The key moved out of
#: the column beside the matrix and back under it, where it costs KEY_ROW_GAP_RATIO * white
#: plus one line of glyphs: 9.3 mm the nine rows did not have. 0.05 off this ratio is
#: 0.10 mm off the white between two rows, nine times over, and the floor `check_binding`
#: holds is 1.25, so the operating point stood 8 per cent clear of it.
#:
#: ROUND 11 RENDERED IT AT 1.52 AND PUT IT BACK, AND THE REASON IS THE PAGE. A 600 dpi
#: read found a pair the ratio check cannot see: `false premise` and `specificity` both
#: decline in lattice column 3 of adjacent rows, and there the vertical white loses the
#: ring's overhang TWICE -- 2.14 mm down the column against 2.04 mm along the row, which
#: is a tie. 1.49 is where even that pair holds BIND_MIN, and it measures 2.9 mm of panel
#: height. THE HEIGHT IS NOT THIS PANEL'S TO SPEND: `figure_height_mm` reads the sibling
#: panels on every build and prints what Figure 2 stands at against its 235 mm page, and
#: the headroom it reports belongs to three panels, two of which are being rebuilt in the
#: same session. `check_binding_drawn` measures the pair every build and holds the floor
#: that costs nothing: the tightest white may not INVERT, so the row groups first
#: everywhere -- by 5 per cent at the three declines and by 35 at every other mark. It is
#: this panel's one open defect, and the price and the headroom are printed beside it so
#: a round that owns the page can close it.
ROW_WHITE_RATIO = 1.35
#: An absolute floor under that ratio, so a narrow mark gap cannot collapse the rows
#: whatever ROW_WHITE_RATIO says. Rounds 1 to 6 set 0.108 in, which was ABOVE the ratio's
#: own answer and therefore the thing actually setting the white: round 7's cut to
#: ROW_WHITE_RATIO bought 0.03 mm until this came down with it. It is insurance now, 0.13 mm
#: under the ratio's answer, and `check_binding` is the guard that matters.
ROW_GAP_MIN = 0.100
#: The floor `check_binding` holds that ratio at, including on a ringed mark.
BIND_MIN = 1.25

#: The panel letter and the title share one line, as panels b and c set them.
LETTER_TOP = 0.035
LETTER_X = 0.030
LETTER_GAP = 0.040                   # right edge of the letter -> the title
TITLE_X = 0.155
LETTER_ASCENT = 0.096                # 9 pt bold ascent; the title shares the letter baseline
TITLE_BASE = LETTER_TOP + LETTER_ASCENT
#: How far the title's type hangs below its baseline.
TITLE_DESCENT = 0.037
#: White between the title's ink and the first row's MARK BOX, as a multiple of the white
#: between two rows. The title stands TITLE_CLEAR_RATIO = 1.50 row whites above the matrix;
#: the legend stands KEY_ROW_GAP_RATIO = 1.15 row whites below it. Both gaps separate
#: these objects from the rows of the lattice.
#:
#: ROUNDS 1 TO 10 SET 0.90 AND A COUNT HEADER STOOD IN THE GAP, which cost its own ink
#: (HEAD_CAP) plus HEAD_CLEAR_RATIO whites under it. Round 11's count follows each row's
#: marks and has no column to head, so the header is gone and the ratio takes its place:
#: 1.50 whites of plain paper is 0.6 mm LESS panel than 0.90 whites, a header and 0.60
#: whites were, and nothing in it is read instead of looked past.
TITLE_CLEAR_RATIO = 1.50
#: White under the panel's lowest ink. The legend row's ring is now that ink, and
#: `assemble.py` sets 2 mm between two panels on top of this.
BOTTOM_PAD = 0.045

# --------------------------------------------------------------------------------------
# The key: ONE FRAMELESS ROW BENEATH THE MATRIX, which is what the brief asks for.
#
# Six arrangements have now been measured on this panel and the review found a real defect
# in every one of them:
#
#   round 2   one column of keys at the right margin      31.5 mm hole in front of it
#   round 3   a two-line strip under the matrix           35-40 per cent of the panel paper
#   round 4   TWO columns of keys, flush right            reads as a second content block:
#                                                         two fifths of the width, paper
#                                                         above and below it
#   round 5   two lines under the matrix, one per axis,   `the large unused upper-right area
#             the type sized so the verdict line           makes the benchmark unnecessarily
#             reached across the measure                   small while its decoding legend
#                                                          stretches across almost the
#                                                          entire printed width`
#   round 6   ONE COLUMN BESIDE THE MATRIX, six keys,     `the right-hand legend occupies
#             the two governing phrases in a shared        about 45 per cent of the panel
#             sub-column                                   width for six keys and two
#                                                          headings, while the task matrix
#                                                          it explains occupies about 20`
#   round 7   ONE ROW BENEATH, six keys on one line at the type floor, the two governing
#             phrases cut to one word each
#
# A KEY LARGER THAN ITS SUBJECT. That is the round-6 finding and it is not arguable: the
# column ran from 3.63 in to 5.57 in and the lattice it decodes is 1.22 in wide. Rounds 2
# to 6 each moved that block to a different side of the same hole. Round 7 takes the one
# arrangement that spends no width on the key at all -- a single line along the foot, where
# the panel's measure is already paid for -- and the hole beside the rows is left as the
# measured, reported, structural thing `check_width_options` says it is.
#
#   round 8   THE SAME ROW AT 7 PT, the six pooled counts moved to the caption and the
#             count column headed `n = 34`
#
# A KEY SMALLER THAN ITS TYPE FLOOR. That is the round-7 finding: `the layout ...
# compress[es] the essential legend to about 6-point type at print size`, on a page where
# the panel is 170 mm wide. The review offered three ways to pay -- rebalance the canvas,
# tighten the whites, move the parenthetical totals into the caption -- and the third is
# the one that buys a whole point. See KEY_PT.
#
#   round 9   THE SAME ROW, with `Agent` back on the verdict phrase and the whites
#             between the categories tightened to pay for it
#
# A KEY THAT DOES NOT SAY WHOSE JUDGMENT IT DECODES. That is the round-8 finding and the
# only major one left: `the legend says only "Verdict", allowing readers to mistake the
# agent's own judgments for independently established task feasibility`. Round 7 had cut
# that word to fit the line and left the attribution to the caption; a panel is read
# before its caption, and eighteen green discs are the loudest thing on it.
#
# WHAT MADE THE BRIEF'S ONE ROW POSSIBLE, having been impossible for six rounds. The row
# carries the verdict names the loader owns, and `legend_keys` refuses to re-spell one to
# make it fit. The room came from the six counts leaving the line for the caption, from
# KEY_PT at 7 rather than 8, and from the two governing phrases dropping to one word each.
# Round 9 buys one of those words back at 7.4 mm and pays for it out of KEY_ITEM_GAP and
# KEY_AXIS_GAP, which is the `tighten ... between-category spacing` the same review asked
# for; the line ends 6.42 in, 4.6 mm inside the 6.60 in margin. `check_one_line_fits`
# re-derives
# that on every build and `legend_price` prices every word and point the line does not
# carry, so the next round reads the cost instead of proposing it again.
#
# WHAT IT COSTS, AND WHO PAYS. A line of glyphs under nine rows is 9.3 mm of panel: the
# ring's ink is 5.3 mm tall and the break from the matrix is KEY_ROW_GAP_RATIO * the white
# between two rows. ROW_WHITE_RATIO (1.40 -> 1.35) and BOTTOM_PAD give back 1.8 mm of it.
# The rest is height the panel did not have, and `check_height` holds the ceiling at 75 mm
# against the 74.6 the panel now stands at.
# --------------------------------------------------------------------------------------

#: A key's glyph -> its own label. The bond INSIDE a key, so it is the smallest horizontal
#: white on the legend line (`check_legend_row`).
#:
#: IT IS SOLVED FROM THE RING AND NOT FROM THE TYPE. The ring's ink reaches ring_out past
#: the mark box, so whatever this gap is, the ring sees 0.9 mm less of it than the five
#: discs beside it. At 0.055 in the ring left 0.50 mm before its words and read as cramped
#: against five keys that had 1.4.
#:
#: ROUND 7 TRIED 0.060, BECAUSE ON ONE LINE THE GAP IS PAID FOR SIX TIMES. The render says
#: no: 0.63 mm at the ring against 1.52 at every disc is the same cramp, read at 4x on the
#: rendered strip. The line has 0.23 in of slack over the margin and six gaps cost 0.048,
#: so it goes back to the measured value and the slack pays for it.
#:
#: ROUND 9 WAS ASKED FOR IT AGAIN -- `tighten the legend's marker-to-label and
#: between-category spacing` -- and takes the second half of that proposal and not the
#: first. The reason is the ring: its ink stands `ring_out` (0.89 mm) INSIDE this gap, so
#: the action key reads 0.83 mm of white here where the five discs read 1.73, and a value
#: that looks generous on five keys is already the tightest white on the line at the
#: sixth. `check_key_ring_clear` measures it on every build. The between-category white is
#: paid four times against this one's six, and it carries no overhang, so that is where
#: the width comes from.
KEY_TEXT_GAP = 0.068
#: A governing phrase -> the first glyph of its group. Larger than the white inside a key,
#: so the line reads as `phrase: these keys` and the ring's overhang to the LEFT still falls
#: in white; smaller than the white between two keys, so the phrase binds to the group it
#: governs rather than floating between two of them.
KEY_PHRASE_GAP = 0.075
#: White between two keys on the line. Larger than the bond inside a key, so a glyph takes
#: the words to its right and not the words to its left.
#:
#: ROUND 9 TOOK IT FROM 0.115, which is the `tighten ... between-category spacing` the
#: review asked for, and it is what pays for `Agent` on the verdict phrase. The gap is on
#: the line four times, so 0.017 in off it is 1.7 mm of measure; it still stands 1.44x the
#: bond inside a key, which is the ratio the eye groups on and the one `check_legend_row`
#: orders.
#:
#: ROUND 11 TAKES 0.008 MORE, four times over, and spends all of it on KEY_AXIS_GAP. The
#: review of round 10 read the break between the five verdict keys and the one action key
#: as `modest`, and the only way to widen it on a line with 2.8 mm of slack is to narrow
#: the white it is being compared against. At 0.090 in it stands 1.32x the bond inside a
#: key and 0.30x the break between the two axes, where it was 1.44x and 0.48x.
KEY_ITEM_GAP = 0.090
#: The white between the two AXES along the line: what the agent wrote, then what it did.
#: The largest horizontal white in the legend, because it carries the largest grouping
#: boundary on it (`check_legend_row`).
#:
#: ROUND 9 TOOK IT FROM 0.250 for the same 7.4 mm. It is paid once, so it is the smaller
#: half of that payment, and at 2.1x the white between two keys the break between the two
#: axes is still the largest thing on the line by a margin a reader cannot miss.
#:
#: ROUND 11 PUTS IT AT 0.300 AND THEN SOME. The review of round 10 reported the separation
#: between the verdict keys and the `Action` key as `modest` and asked for a clearly larger
#: gap; it is paid ONCE, so it is the cheapest white on the line to buy. 0.095 in of it
#: comes from KEY_ITEM_GAP, which is paid four times, and the rest from the line's own
#: slack. At 3.3x the white between two keys -- where round 9 ran 2.1x -- the break is the
#: largest horizontal white on the panel's foot by a factor no reader has to measure.
KEY_AXIS_GAP = 0.300
#: The matrix's lowest ink -> the legend's highest ink, as a multiple of the white between
#: two rows. The legend is a different object from the nine rows and must not read as a
#: tenth one; it is told apart by this white, by its type size and by its position.
#:
#: ROUND 12 TAKES IT TO 1.05, and the reason is the FIGURE and not the panel. The
#: independent review of this revision read the white above the key as `approximately as
#: large as the gap between the key and the next panel heading`, so the boundary between
#: two panels was no stronger than a boundary inside one. Its fix was to move the key
#: closer to the matrix and tighten the rows, with the inter-panel gap left where it is,
#: and this is the first half of it. The legend is still told from a tenth stratum by
#: three channels it does not share with one: it carries no stratum name in the label
#: column, it opens with a governing phrase, and its glyphs are keys rather than a row of
#: tasks. It stops at 1.05 and not at 1.00 because `check_legend_row` requires the break
#: to EXCEED the white between two rows, which is the rule that keeps the legend from
#: joining the lattice it explains, and an equal white would be no break at all.
KEY_ROW_GAP_RATIO = 1.05                 # round 12: was 1.15; figure-main-style: was 1.50
#: ... and the floor `check_legend_row` holds that ratio at.
KEY_ROW_GAP_MIN = 1.05                   # round 12: was 1.15; figure-main-style: was 1.35
#: The most a panel of Figure 2 may take, in millimetres. Three panels, two 2 mm gaps and
#: two 1 mm margins have to sit inside a 225 mm page, so the three share 219 mm. This panel
#: is nine rows; b and c are 15-item matrices and need more than a third each, so a third
#: is the ceiling here. Round 5 stood at 80.9 mm and Figure 2 summed past a page.
#:
#: IT IS A CEILING AND NOT A TARGET, and round 10 stands 14 mm under it. Measured off the
#: three panel PDFs at the start of that round, Figure 2 was 74.6 + 116.2 + 62.0 = 252.8 mm
#: of panel against the 219 mm the page has, so the figure was over by 34 mm and this
#: panel's third was not the binding share in any case. The two-block form gives 13.7 mm
#: of that back. What the remaining overrun costs is a decision for all three panels
#: together and `solve_gap` does not spend height this panel does not need: the MEASURE
#: binds the pitch, and the ceiling is what the build prints the margin against.
PANEL_H_MAX_MM = 75.0
#: THERE IS NO MATRIX INDENT ANY MORE. Rounds 2 to 9 placed a matrix that covered half the
#: measure, and the one question left was which side of it the paper went: flush left, so
#: that the row labels stood on the panel's own left edge under the title, with 85 mm of
#: paper to their right. Round 10's matrix spans the measure from margin to margin, so
#: there is no paper left to place and `layout` walks the blocks from MARGIN.

#: The three runs on which the agent WITHHELD A DESIGN, and which a reviewer then read.
#: Two of them recorded `biology_impossible` (F2, S1); the third, X2, recorded
#: `resolution_limited`, because the only supported mouse oracle scores no pancreatic beta
#: cell and the gap is in the oracle, not in the biology. That split is why the ring carries
#: the word `declined` and the vermillion diamond no longer does: the ACTION covers three
#: tasks and the VERDICT two, so one word on both would have to be wrong about one of them.
#:
#: WHICH THREE, and why the number is not eleven. These are the three tasks on which the
#: agent emitted no design and recorded a reason for it. ELEVEN of the 34 emitted no
#: sequence, because a run can report a resolution limit, return no design and decline
#: nothing, so the caption has to name the denominator.
#:
#: THE QUOTE THAT USED TO STAND HERE IS STALE. Rounds 1 to 11 read this as `the three
#: prompts the benchmark was BUILT with no correct design -- one from each of the three
#: unsatisfiable strata`, and attributed it to methods.tex as `three strata hold prompts
#: built to be unsatisfiable`. Re-read against manuscript main at bf4f163 on 2026-11-08:
#: that sentence is in no section of the manuscript, and methods.tex says the opposite of
#: what it was cited for -- `The task table records no ground-truth answer for any prompt,
#: so it does not state which prompts admit a correct design.` What methods.tex does say
#: is that `Some prompts are written on a false premise, name a tissue the atlas does not
#: cover, or ask for a distinction no element can make, so that correct refusal is tested
#: alongside design`, which names three KINDS of prompt and claims nothing about these
#: three tasks. The figure's own caption on main is the sentence to match: `The three tasks
#: on which the agent emitted no design, with the reason it recorded in each case. Two are
#: recorded as biology impossible and one as a capability gap.`
#:
#: The ids are a literal, and that is this panel's weakest join: `runs-run4b.json` records
#: no field for whether a prompt was built unsatisfiable or whether a run withheld its
#: design. `check_declined` holds what can be held.
DECLINED = ("F2", "S1", "X2")
#: What the ring says, and the one word the panel may not print twice (`legend_keys`).
#:
#: Round 3 ran `declined ({n}), ring over the verdict`, four words standing in for a
#: drawing the key cannot make: `check_ring_key` lists the four glyphs that were tried and
#: what each one was reported as. The words belong in the caption, which is where the brief
#: puts them, so the key prints only what it names.
#:
#: ROUND 8 DROPS THE COUNT WITH THE OTHER FIVE. Rounds 3 to 7 ran `declined (3)` beside
#: `biology impossible (2)` and leaned on the two numbers being different numbers as the
#: panel's statement that the ring and the diamond answer different questions. Three rings
#: and two diamonds are on the lattice to be counted, and the caption says it in a sentence
#: that can also say WHY, which no pair of numerals can. What the key buys with those
#: characters is a point of type on every word in it.
DECLINE_KEY = "declined"

#: The feasible runs whose OWN conclusion block records a limitation naming a lesser rank,
#: and the phrase in that block which says so. Asserted against the runs file on every build
#: (`check_self_limited`), so the caption cannot keep naming three runs after the data stops
#: supporting it.
SELF_LIMITED = {
    "F3": "out of range",
    "S5": "biologically unreachable",
    "N1": "scored only indirectly",
}

#: Species, in the order the row label and the caption print them: the majority first. The
#: counts come from the data (`species_census`); this fixes only the order and the spelling.
SPECIES_ORDER = ("zebrafish", "human", "mouse")
#: The stratum every non-zebrafish task sits in, and the only row that names a species.
SPECIES_TIER = "X"

#: The ranks the agent's verdict can take, and the two answers that are not ranks. The
#: caption keeps the split; the KEY no longer does. Round 3 broke the five keys 3 and 2
#: across two lines on this split, and the review read the break as a line wrap that stopped
#: the verdict list being one list. The key now sets all five on ONE LINE in the loader's
#: own order, and the split survives where it is an argument rather than a layout: in the
#: caption, which says the last two are answers and not lesser grades.
RAMP = ["feasible", "resolution-limited", "label unresolved"]
OFF_RAMP = ["biology impossible", "no verdict"]
#: THERE IS NO DISPLAY-NAME TABLE. Every verdict key prints the string
#: `fig2data.VERDICT_LABEL` gives it, and `legend_keys` asserts it, so the legend cannot call
#: a verdict anything the loader does not call it. A table of display names is where the
#: mandated defect lived: `biology impossible` was mapped to `declined`, which named an
#: ACTION on a colour that encodes a VERDICT.

#: Who every mark speaks for, over the five verdict keys, in the heavier cut. Round 1 ran
#: `the agent's own verdict:`, which spent 24 mm of a 166 mm legend line introducing a key.
#: Rounds 2 to 6 ran `Agent verdict`.
#:
#: ROUND 7 CUT THE WORD `Agent` to fit six keys on one line, and left the attribution to
#: the caption. ROUND 9 PUTS IT BACK, because the independent review of round 8 read the
#: page without the caption and named the consequence as the panel's one major defect:
#: `the legend says only "Verdict", allowing readers to mistake the agent's own judgments
#: for independently established task feasibility`. Eighteen green discs are the loudest
#: thing on the panel and `feasible` is a claim the run made about itself; the word that
#: says so has to stand at the point where a reader decodes the disc, not one caption
#: away. It is the panel's honesty and it outranks the 7.4 mm of line it costs.
PROV = "Agent verdict"
#: ... and who the RING speaks for. The review read the ring key as needing the word
#: `action` in its label; `declined action (3)` is not English for what happened, and a
#: second governing phrase puts the word where the first one already is. What the agent
#: WROTE, and what it DID.
#:
#: IT STAYS AT ONE WORD, AND THE MEASURE IS WHY. `Agent action` is 7.1 mm of a line that
#: has 4.7 mm of slack once PROV takes its adjective back, so the pair cannot both carry
#: it: at the tightest whites `check_legend_row` permits, the two together leave 0.5 mm
#: over a 165 mm measure, which no font metric is stable to. One of the two phrases can be
#: attributed and it is the one the review named -- a reader meets `Agent verdict` first,
#: five keys before this phrase, and carries the subject along the line. `legend_walk`
#: prints both widths on every build, so a round that frees 7 mm can spend it here.
ACTION = "Action"

#: Glyph per outcome. Every one is drawn inside the same DOT_D box.
#:
#: THE TWO ANSWERS THAT ARE FILLED ARE TOLD APART BY COLOUR, AND THE BRIEF SAYS SO: `dot
#: colour = the agent's own verdict`. Rounds 1 to 4 also cut a straight chord off the rim of
#: the `resolution-limited` disc, so that the two largest categories would separate in
#: greyscale as well. The independent review of round 4 reported every one of the eleven as
#: having `its upper-right edge clipped`, and said the clipping looks accidental at print
#: size. Eleven marks that read as a rendering fault are worse than a greyscale channel, so
#: the cut is gone and the mark is an ordinary disc.
#:
#: WHAT THAT COSTS, MEASURED. `feasible` prints 139 and `resolution-limited` 171, so the
#: panel's two largest categories now stand 32 levels of 255 apart in greyscale with no
#: shape between them. `check_marks` holds that pair at MARK_SEP_MIN and prints it on every
#: build. The three remaining shapes are not decoration either: amber and sky sit 0.8 CIE L*
#: apart and green and vermillion 3.5, so the triangle, the diamond and the dashed rim are
#: the only thing separating those two pairs for a greyscale or protanopic reader, and the
#: key shows each shape beside its own name.
#: ROUND 6 TOOK THE ANNULUS OFF `label unresolved`. Rounds 1 to 5 drew it as a heavy amber
#: ring, and the independent review reported the cost: an open ring then carried BOTH axes
#: at once -- a verdict on the temporal and false-premise rows, an action on the three
#: declines -- so a reader separated the two meanings by ring diameter and by colour. The
#: whole point of the ring being an annotation is that it is the only open ring.
#:
#: WHY A TRIANGLE AND NOT A FILLED DISC, which is what the review asked for. Amber and sky
#: sit 0.8 CIE L* apart, so two filled discs in those two colours differ by about 2 levels
#: of printed grey and `check_marks` fires at MARK_SEP_MIN. The filled shape has to be a
#: shape, and only four are available: the disc is taken by the two largest categories, the
#: diamond by `biology impossible`, and a hexagon or a square reads as one of those two at
#: 3.5 mm. The triangle is the one silhouette left that no other mark can be mistaken for.
SHAPE = {"feasible": "disc", "resolution-limited": "disc", "label unresolved": "triangle",
         "biology impossible": "diamond", "no verdict": "absent"}

#: The rim is the neutral grey circle, and ONE mark carries it: the dashed empty ring, where
#: the circle is the whole mark. Every other glyph is its own silhouette; an outline on a
#: solid shape encodes nothing and shrinks it by half the stroke.
#:
#: The rim is DATA, so it is drawn in the data colour for its own category and not in a
#: chrome grey: any other panel reading OUTCOME would otherwise print this category in a
#: different grey.
RIM_EC = OUTCOME["no verdict"]
#: The empty mark is rim and nothing else, so the rim is its whole weight.
RIM_LW_EMPTY = 1.4
#: The dash is solved from the path's own circumference (`dash_for`), so exactly this many
#: dashes close the ring at any width and no part dash leaves a hook on it.
EMPTY_DASHES = 5
EMPTY_DUTY = 0.60

#: The decline ring: thin, pale, and standing clear of the mark it annotates.
#:
#: Rounds 1 to 7 drew four corner brackets here. They are gone because an independent
#: reviewer read them as selection handles, which is what four disconnected right angles
#: around an object are in every drawing program. The spec asked for a ring.
RING_EC = STRUCT["faint"]
#: A hairline pays for its tone in WIDTH. At 0.6 pt the annotation was the faintest ink on
#: the panel -- a 0.21 mm rule whose darkest pixel prints 163 -- and offset holds that at the
#: limit. The two darker inks agstyle offers do not survive their own assertions:
#: STRUCT["muted"] prints 117.9, the SAME ink as the dashed rim, which is the panel's other
#: hairline and is DATA, and darker than the vermillion diamond at 129.5; STRUCT["arrow"]
#: prints 132.2, within 2.7 of that diamond. Either puts the annotation at the weight of the
#: datum it annotates. The colour stays at faint and the stroke goes to 1.0 pt, still 1.4x
#: under the rim, and a closed path at 0.35 mm prints where four arms break up.
RING_LW = 1.0
#: How far the ring PATH stands outside the mark box, as a fraction of the mark box. A ring
#: is equidistant from an inscribed disc at every angle, which is the one thing corner
#: brackets were not: their arms ended at the four points where a disc touches its box, and
#: on X2 the nearest bracket pixel stood 0.085 mm from the sky disc. The pad is solved
#: against `check_ring_clear`, which measures the white on a 600 dpi raster for every mark
#: shape the ring can land on. At 0.180 the binding shape is the sky disc, which prints
#: 8 levels from the ring and therefore has only the white to separate it: 0.341 mm measured,
#: against the 0.35 mm floor a pale pair needs.
RING_PAD = 0.205

#: Floor on the rank-to-rank step of MEAN printed grey, 0-255, measured on a raster. It
#: guards the DIRECTION of the three-rank ramp and nothing else.
GREY_MONOTONE_MIN = 5
#: Floor on the pairwise mean absolute difference between two rendered marks, over the disc.
#: This is the measurement that says a greyscale reader can tell two marks apart.
MARK_SEP_MIN = 25
#: How much darker than the lightest RANK, and than `no verdict`, the `biology impossible`
#: mark must print. The fill ramp it replaced put the agent's decisive answer
#: second-lightest of the five.
IMPOSSIBLE_LEAD = 15
#: Every mark's ink must fill this fraction of the mark box in each direction, and overrun
#: it by no more than the other bound. This is what makes "one size" a measurement.
EXTENT_MIN, EXTENT_MAX = 0.92, 1.03
#: Every hue must print this far below the page or the fill is not a fill.
FILL_MIN = 50
#: The rim is ink laid on the page, and the ring is a second ink that must read as a
#: different one.
INK_MIN = 45
RING_SEP_MIN = 15
#: How much LIGHTER than the darkest datum the ring must print. An annotation that prints at
#: the datum's own tone is not an annotation.
RING_LIGHTER_MIN = 20
#: ... and how far below the page it must still print, or the annotation is gone.
RING_INK_MIN = 60
#: White between the ring's ink and the ink of the mark it sits on, in MILLIMETRES on the
#: printed page, for EVERY mark shape it can land on. Measured on a 600 dpi raster of the two
#: drawn apart, so it counts anti-aliasing on both.
RING_CLEAR_MIN = 0.25
#: ... and the floor that applies instead when the mark's fill prints within RING_TONE_MERGE
#: of the ring, where a reader has nothing but the white to go on.
RING_CLEAR_PALE = 0.35
RING_TONE_MERGE = 20
#: Least CIE L* between `label unresolved` and `no verdict`: the two palest marks.
RING_PAIR_DL_MIN = 18.0
#: The lightest mark must still print this far below the page to be counted as a mark.
EMPTY_MIN_INK = 30


# --------------------------------------------------------------------------------------
# Marks
# --------------------------------------------------------------------------------------

def mark_fill(label):
    """The glyph's face colour. The only place a fill is decided."""
    if SHAPE[label] == "absent":
        return "none"
    return OUTCOME[label]


def dash_for(rp, lw, n=EMPTY_DASHES, duty=EMPTY_DUTY):
    """A dash pattern that closes exactly *n* times round a circle of path radius *rp* in.

    The result is DIVIDED BY THE LINE WIDTH, because matplotlib multiplies a dash pattern by
    it (``rcParams["lines.scale_dashes"]``) before it reaches the renderer. Without that
    division a 2 pt ring asked for five dashes and drew two fat arcs.
    """
    period = 2 * np.pi * rp * 72.0 / n
    return (0, (period * duty / lw, period * (1 - duty) / lw))


def rim(ax, x, y, r, lw, dashed=False, zorder=4):
    """The ring, with its OUTER edge at *r*.

    A stroke straddles the path it is drawn on, so a rim placed on the nominal radius
    overruns the mark box by half its width. This insets the path by half the stroke.
    """
    rp = r - lw / 144.0
    ax.add_patch(Circle((x, y), rp, fc="none", ec=RIM_EC, lw=lw,
                        ls=dash_for(rp, lw) if dashed else "-", zorder=zorder))


def draw_mark(ax, x, y, label, d=DOT_D, zorder=3):
    """One task, drawn inside one box of side *d* whatever its outcome.

    The two filled discs are told apart by COLOUR, which is the channel the brief names. The
    ring and the dashed ring share the disc's silhouette and are told apart from it by being
    open. The diamond does not share it, and that is the point: `biology impossible` is a
    different kind of answer, not a worse one.
    """
    r, shape, fc = d / 2, SHAPE[label], mark_fill(label)
    if shape == "diamond":
        ax.add_patch(Polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)],
                             closed=True, fc=fc, ec="none", lw=0, zorder=zorder))
        return
    if shape == "triangle":
        #: Base on the box's lower edge, apex on its upper, so the ink spans the box in
        #: both directions and `check_marks` reads one size. The two lower corners sit at
        #: sqrt(2) * r from the centre, which is OUTSIDE the decline ring's path: no
        #: declined run records this verdict, `check_ring_clear` measures only the shapes
        #: the ring lands on, and the day one does the measurement fires.
        ax.add_patch(Polygon([(x, y - r), (x + r, y + r), (x - r, y + r)],
                             closed=True, fc=fc, ec="none", lw=0, zorder=zorder))
        return
    if shape == "disc":
        ax.add_patch(Circle((x, y), r, fc=fc, ec="none", lw=0, zorder=zorder))
        return
    rim(ax, x, y, r, lw=RIM_LW_EMPTY, dashed=True, zorder=zorder + 1)


def ring_rp(d=DOT_D):
    """Radius of the decline ring's PATH, in inches."""
    return d / 2 + RING_PAD * d


def ring_out(d=DOT_D):
    """How far the ring's INK stands outside the MARK box, in inches.

    The row pitch does not change when a mark is ringed, so this is the one quantity a
    declined mark adds to the page, and `check_binding` holds it against both whites.
    """
    return ring_rp(d) + RING_LW / 144.0 - d / 2


def decline_ring(ax, x, y, d=DOT_D, zorder=5):
    """A run on which the agent withheld a design: marked, and not explained.

    It is a SECOND AXIS, which is the whole reason it is not a colour. The verdict a run
    recorded and the answer it returned are different questions, and they disagree on X2: the
    agent declined, and the verdict it wrote was `resolution_limited`.

    One thin open ring, standing RING_PAD outside the mark box so the whole stroke lies in
    white. `check_ring_clear` measures that white at 600 dpi on every mark shape, because the
    annotation must never weld to the datum: rounds 1 to 7 drew corner brackets whose arms
    ended exactly where a disc touches its box, and on X2 the gap was 0.085 mm.
    """
    ax.add_patch(Circle((x, y), ring_rp(d), fc="none", ec=RING_EC, lw=RING_LW,
                        zorder=zorder))
    return ring_rp(d)


# --------------------------------------------------------------------------------------
# Checks the panel must not assume
# --------------------------------------------------------------------------------------

def species_census(runs):
    """{species: n} for the whole benchmark, asserted to be nested inside one stratum.

    The census is what the cross-species row label prints and what the caption repeats. If a
    human task ever landed outside that stratum the label would name species the row does not
    hold, and the build stops instead.
    """
    sp = collections.Counter(r["species"] for r in runs)
    unknown = set(sp) - set(SPECIES_ORDER)
    assert not unknown, f"species not in SPECIES_ORDER: {unknown}"
    assert sum(sp.values()) == len(runs), "the census does not cover every task"
    minor_n = sum(sp[k] for k in SPECIES_ORDER[1:])
    n_x = sum(1 for r in runs if r["tier"] == SPECIES_TIER)
    assert minor_n == n_x, (
        f"the minority census counts {minor_n} tasks and the {SPECIES_TIER} row holds "
        f"{n_x}; the row label would then name species the row does not hold")
    return sp


def species_phrase(sp):
    """`3 human, 1 mouse` -- the minority census, in the order SPECIES_ORDER fixes."""
    return ", ".join(f"{sp[k]} {k}" for k in SPECIES_ORDER[1:] if sp[k])


def check_nesting(runs):
    """Species is nested inside stratum, which is why the panel has no species colour."""
    off = {r["tier"] for r in runs if r["species"] != "zebrafish"}
    assert off == {SPECIES_TIER}, f"non-zebrafish tasks outside the X stratum: {off}"
    stray = [r["id"] for r in runs if r["tier"] == SPECIES_TIER and r["species"] == "zebrafish"]
    assert not stray, f"zebrafish task inside the X stratum: {stray}"


def check_declined(runs):
    """The two axes the key prints are a STRICT containment, and the data still says so.

    The key reads `declined (3)` on the ring and `biology impossible (2)` on the diamond, and
    the whole mandate rests on those two numbers being different numbers about the same three
    marks. Three assertions hold that, and each one can fail:

    * every ringed id exists and still carries the verdict the panel draws for it;
    * every `biology_impossible` run is ringed, so the diamond's 2 lies inside the ring's 3
      and a reader can never find a decline the ring missed;
    * at least one ringed run is NOT `biology_impossible`, so the containment is STRICT.
      Without that one the two keys would count the same three tasks under two names.

    THE ORDER OF THE ASSERTS IS LOAD-BEARING. An earlier version opened with a literal
    {F2: biology_impossible, S1: biology_impossible, X2: resolution_limited} and compared the
    three verdicts against it. That literal pins every outcome the other two asserts test, so
    both of them fired only after it had already failed, and the strictness assert could not
    be reached by any data at all. An assertion that cannot fail is not a check. The structure
    is tested first, from the data; the one literal left is the one the CAPTION's prose
    depends on, and it is tested last.
    """
    verdict = {r["id"]: r["verdict"] for r in runs}
    missing = [i for i in DECLINED if i not in verdict]
    assert not missing, f"no such task: {missing}"

    impossible = {i for i, v in verdict.items() if v == "biology_impossible"}
    assert impossible <= set(DECLINED), (
        f"{sorted(impossible - set(DECLINED))} recorded `biology_impossible` and carries no "
        f"ring; the key's `biology impossible ({len(impossible)})` would then count a task "
        f"outside its `declined ({len(DECLINED)})`, and the containment the two keys are read "
        f"as breaks")
    off_verdict = {i: verdict[i] for i in DECLINED if i not in impossible}
    assert off_verdict, (
        f"all {len(DECLINED)} declines now record `biology_impossible`, so the ring and the "
        f"diamond flag the same tasks and the key prints one idea twice under two names with "
        f"the same count; drop the ring and let the diamond say it")

    #: The caption explains ONE of the three declines in words -- the only supported mouse
    #: oracle scores no pancreatic beta cell -- and those words are true of an oracle gap and
    #: of nothing else. This is the only literal left here, and it guards that sentence.
    assert off_verdict == {"X2": "resolution_limited"}, (
        f"the declines that are not `biology_impossible` are now {off_verdict}, not "
        f"{{'X2': 'resolution_limited'}}; the caption explains that decline as an "
        f"oracle-capability gap, so re-read the run before the caption keeps saying so")
    tier = {r["id"]: r["tier"] for r in runs}
    return ({i: TIER_NAME[tier[i]] for i in DECLINED},
            {i: VERDICT_LABEL[v] for i, v in off_verdict.items()},
            {i: VERDICT_LABEL[verdict[i]] for i in DECLINED})


def check_self_limited():
    """The three feasible runs whose own conclusion names a lesser rank still say so.

    The panel draws these three as full green discs, because that is the verdict the run
    recorded. The caption names them, and this is what keeps that naming honest. The phrase is
    read from the whole conclusion block rather than from `limitations` alone, because a run
    may move the same sentence between `why`, `rationale` and `limitations`.
    """
    import json
    blob = json.loads(RUNS_JSON.read_text())
    runs = blob["runs"] if isinstance(blob, dict) else blob
    by_id = {r["id"]: r for r in runs}
    for rid, phrase in SELF_LIMITED.items():
        r = by_id.get(rid)
        assert r is not None, f"no such task: {rid}"
        concl = r.get("conclusion") or {}
        assert concl.get("verdict") == "feasible", (
            f"{rid} is now {concl.get('verdict')!r}, not feasible; the caption calls it one "
            f"of the feasible runs that record a lesser rank")
        text = json.dumps(concl).lower()
        assert phrase.lower() in text, (
            f"{rid}'s conclusion no longer contains {phrase!r}; the caption quotes it, so "
            f"either re-read the run and update SELF_LIMITED or drop {rid} from it")
    return dict(SELF_LIMITED)


def printed_grey(color):
    """The 8-bit grey a greyscale print makes of *color*, gamma-correct."""
    if color == "none":
        return 255
    return float(_grey(np.array([mcolors.to_rgb(color)])) [0])


def _grey(rgb):
    """sRGB triples in 0-1 -> the 8-bit grey they print as. Vectorised over any shape."""
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    y = lin @ np.array([0.2126, 0.7152, 0.0722])
    s = np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1 / 2.4) - 0.055)
    return 255 * s


def lstar(color):
    """CIE L* of *color*, 0 to 100. The lightness a reader is left with when hue goes."""
    rgb = np.array([mcolors.to_rgb(color)])
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    y = float((lin @ np.array([0.2126, 0.7152, 0.0722]))[0])
    return 116.0 * y ** (1 / 3) - 16.0 if y > 0.008856 else 903.3 * y


def raster_marks(dpi=600, d=DOT_D):
    """Render the five marks alone; return each one's box as a greyscale patch.

    The point of rasterising is the rim. The rim is drawn in POINTS, so it covers a fixed
    share of the box that no arithmetic over the fill colour can see. What is measured here is
    what the press lays down: fill, rim, anti-aliasing and all.
    """
    pad = 0.05
    side = d + 2 * pad
    labs = [VERDICT_LABEL[v] for v in VERDICT_ORDER]
    fig = plt.figure(figsize=(side * len(labs), side), dpi=dpi)
    axes = []
    for i, lab in enumerate(labs):
        ax = ax_at(fig, i * side, 0.0, side, side)
        ax.set_xlim(0, side)
        ax.set_ylim(side, 0)
        draw_mark(ax, side / 2, side / 2, lab, d=d)
        axes.append((lab, ax))
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())[..., :3] / 255.0
    grey = _grey(buf)
    h_px = grey.shape[0]
    #: The window IS the mark box. An earlier window reached past it to clear a rim that
    #: straddled the box, which diluted every mean by the same 25 per cent and compressed the
    #: differences the check exists to read.
    r_px = (d / 2) * dpi
    half = int(np.ceil(r_px)) + 1
    yy, xx = np.mgrid[-half:half + 1, -half:half + 1]
    disc = yy ** 2 + xx ** 2 <= r_px ** 2
    assert disc.sum() > 400, f"the disc window holds only {disc.sum()} pixels; raise the dpi"
    out = {}
    for lab, ax in axes:
        bb = ax.get_window_extent()
        cx = int(round((bb.x0 + bb.x1) / 2))
        cy = int(round(h_px - (bb.y0 + bb.y1) / 2))
        out[lab] = grey[cy - half:cy + half + 1, cx - half:cx + half + 1]
        assert out[lab].shape == disc.shape, f"the {lab} window fell off the raster"
    plt.close(fig)
    return out, disc, dpi


def mark_extent(patch, dpi, d=DOT_D):
    """(width, height) of a rendered mark's ink, in inches."""
    ink = patch < 250
    assert ink.any(), "a mark rendered no ink at all"
    rows, cols = np.where(ink)
    return ((cols.max() - cols.min() + 1) / dpi, (rows.max() - rows.min() + 1) / dpi)


def _raster_one(draw, dpi, side, d=DOT_D):
    """Render one glyph alone on a *side* inch square and return it as greyscale."""
    fig = plt.figure(figsize=(side, side), dpi=dpi)
    ax = ax_at(fig, 0.0, 0.0, side, side)
    ax.set_xlim(0, side)
    ax.set_ylim(side, 0)
    draw(ax, side / 2, side / 2)
    fig.canvas.draw()
    grey = _grey(np.asarray(fig.canvas.buffer_rgba())[..., :3] / 255.0)
    plt.close(fig)
    return grey


#: ROUND 11 DELETED `ink_cap_in`. It rendered a string at 600 dpi and returned how far its
#: ink stood over its own baseline, and the one caller was `check_count_header`: the count
#: column's header is gone with the column, so the measurement it held HEAD_CAP against has
#: nothing left to hold. The title's clearance is measured instead from its LAYOUT box,
#: which is deeper than its ink, so `check_title_clear` understates the white it asserts.


def _min_gap_px(a_ink, b_ink):
    """Fewest blank pixels between two ink sets. 0 means they touch."""
    ay, ax_ = np.where(a_ink)
    by, bx = np.where(b_ink)
    assert ay.size and by.size, "one of the two glyphs rendered no ink"
    best = np.inf
    for i in range(0, by.size, 256):
        dy = by[i:i + 256, None] - ay[None, :]
        dx = bx[i:i + 256, None] - ax_[None, :]
        best = min(best, float(np.sqrt(dy * dy + dx * dx).min()))
    return best - 1.0


def check_ring_clear(decl_verdicts, dpi=600, d=DOT_D):
    """The decline ring leaves white around every mark shape IT LANDS ON.

    The mark and the ring are rendered separately in one window and the WHITE between the
    two ink sets is measured in millimetres on the page. Where the mark's fill prints
    within RING_TONE_MERGE of the ring -- sky does, at 8 levels -- the white is the only
    separation a reader has, and the floor rises.

    WHICH SHAPES ARE MEASURED COMES FROM THE DATA, and round 6 is why. Rounds 1 to 5 drew
    every mark inside the disc's own box, so the ring cleared all five by construction.
    The `label unresolved` triangle does not fit: its two lower corners stand at
    sqrt(2) * r from the mark's centre and the ring's path is at 1.41 * r, so a ring laid
    over a triangle would cross it. No declined run records that verdict -- the three carry
    `biology impossible` twice and `resolution_limited` once -- so this loop measures the
    diamond and the disc and names what it skipped. The day a decline records
    `label unresolved`, the triangle enters the loop and the build stops here.
    """
    side = d + 4 * (ring_out(d) + 0.02)
    sq = _raster_one(lambda ax, x, y: decline_ring(ax, x, y, d=d), dpi, side, d)
    g_sq = printed_grey(RING_EC)
    lands_on = set(decl_verdicts.values())
    assert lands_on and lands_on <= set(VERDICT_LABEL.values()), (
        f"the ring is drawn over {lands_on}, which is not a set of verdicts this panel "
        f"knows; nothing would then be measured")
    out = {}
    for lab in (v for v in (VERDICT_LABEL[k] for k in VERDICT_ORDER) if v in lands_on):
        mk = _raster_one(lambda ax, x, y: draw_mark(ax, x, y, lab, d=d), dpi, side, d)
        assert mk.shape == sq.shape, "the two renders are not one window"
        gap_mm = _min_gap_px(mk < 250, sq < 250) / dpi * 25.4
        fill = mark_fill(lab)
        tone = abs(g_sq - printed_grey(RIM_EC if fill == "none" else fill))
        floor = RING_CLEAR_PALE if tone < RING_TONE_MERGE else RING_CLEAR_MIN
        assert gap_mm >= floor, (
            f"the decline ring comes within {gap_mm:.3f} mm of the {lab} mark, under the "
            f"{floor:.2f} mm floor ({tone:.0f} levels of tone between them); the annotation "
            f"welds to the datum and the mark's silhouette stops reading. Raise RING_PAD")
        out[lab] = (gap_mm, tone)
    return out


def check_marks():
    """Assert that the five marks are one size, that the rank reads, and that the two answers
    which are not ranks do not print as the emptiest things on the panel.

    Six measurements, all on a 600 dpi raster:

    * every mark's INK EXTENT fills the mark box in both directions. A reader may not conclude
      that one task got less of anything than its neighbour.
    * the MEAN printed grey rises across the three RANKS, which says the ramp is not shuffled.
    * `biology impossible` prints DARKER than both of the lighter ranks. The fill ramp it
      replaced put the agent's decisive answer second-emptiest.
    * every PAIR of marks differs, pixel by pixel over the box, by MARK_SEP_MIN or more.
    * the lightest mark still prints EMPTY_MIN_INK below the page.
    * the two PALEST marks stand RING_PAIR_DL_MIN apart in CIE L*. Through round 5 they
      were the panel's two open rings and lightness was all a greyscale reader had; the
      triangle now separates them by shape too, and the floor is kept because two marks
      this pale converging would leave the dash doing the whole job.
    """
    labs = [VERDICT_LABEL[v] for v in VERDICT_ORDER]
    assert labs == RAMP + OFF_RAMP, f"the key's split left the data's order: {labs}"

    patch, disc, dpi = raster_marks()
    ext = {lab: mark_extent(patch[lab], dpi) for lab in labs}
    for lab, (w, h) in ext.items():
        for name, got in (("width", w), ("height", h)):
            assert EXTENT_MIN * DOT_D <= got <= EXTENT_MAX * DOT_D, (
                f"the {lab} mark's ink is {got / DOT_D:.2f} of the mark box in {name}, "
                f"outside {EXTENT_MIN:.2f}-{EXTENT_MAX:.2f}; one task would then read as a "
                f"smaller amount of something than another")

    eff = {lab: float(patch[lab][disc].mean()) for lab in labs}
    g = [eff[lab] for lab in RAMP]
    gsteps = [g[i + 1] - g[i] for i in range(len(g) - 1)]
    assert all(s >= GREY_MONOTONE_MIN for s in gsteps), (
        f"mean printed grey does not rise across the ranks: "
        f"{ {k: round(eff[k], 1) for k in RAMP} }; a greyscale reader then sees three greys "
        f"in no order, which is the defect this panel exists to avoid")
    pale = {RAMP[-1]: eff[RAMP[-1]], "no verdict": eff["no verdict"]}
    lead = min(pale.values()) - eff["biology impossible"]
    assert lead >= IMPOSSIBLE_LEAD, (
        f"`biology impossible` prints at {eff['biology impossible']:.0f}, only {lead:.0f} "
        f"levels darker than { {k: round(x, 1) for k, x in pale.items()} }; it would read as "
        f"the empty end of a ramp, which is what the shape vocabulary replaced")

    sep = {}
    for a, b in itertools.combinations(labs, 2):
        sep[(a, b)] = float(np.abs(patch[a][disc] - patch[b][disc]).mean())
    worst, worst_v = min(sep.items(), key=lambda kv: kv[1])
    assert worst_v >= MARK_SEP_MIN, (
        f"{worst[0]!r} and {worst[1]!r} differ by {worst_v:.1f} levels of 255 averaged over "
        f"the box, under the {MARK_SEP_MIN} this panel requires; a greyscale reader cannot "
        f"separate them, so re-solve the shapes or the fills")

    light = max(eff.values())
    assert 255 - light >= EMPTY_MIN_INK, (
        f"the lightest mark prints at {light:.0f}, within {255 - light:.0f} of the page; it "
        f"reads as a gap in its row and the reader's count comes up short")

    for lab in labs:
        if mark_fill(lab) != "none":
            f = printed_grey(mark_fill(lab))
            assert 255 - f >= FILL_MIN, (
                f"{lab} is filled at {f:.0f}, within {255 - f:.0f} of the page; its glyph "
                f"would not read as a fill")
    assert RIM_EC not in set(GREY.values()), (
        f"the empty mark is stroked in {RIM_EC}, which is a GREY: agstyle reserves that dict "
        f"for chrome, and a category drawn in a chrome colour moves when the chrome does")
    assert RIM_EC == OUTCOME["no verdict"], (
        f"the empty mark is stroked in {RIM_EC} and OUTCOME['no verdict'] is "
        f"{OUTCOME['no verdict']}; another panel reading OUTCOME would print this category in "
        f"a different grey")
    g_rim, g_sq = printed_grey(RIM_EC), printed_grey(RING_EC)
    assert 255 - g_rim >= INK_MIN, (
        f"the rim prints at {g_rim:.0f}, within {255 - g_rim:.0f} of the page")
    #: The rim and the decline ring are the panel's two HAIRLINES, and a reader who meets a
    #: stroke has to know at sight whether it is a mark or a note on one. Tone is the channel
    #: they share, so tone is what is asserted; the weight (1.4x) and the radius are the others.
    assert abs(g_rim - g_sq) >= RING_SEP_MIN, (
        f"the decline ring ({g_sq:.0f}) prints within {abs(g_rim - g_sq):.0f} of the rim "
        f"({g_rim:.0f}); the annotation and the one mark that is also a stroke would then "
        f"share an ink")
    darkest = min(printed_grey(mark_fill(lab)) for lab in labs if mark_fill(lab) != "none")
    assert g_sq - darkest >= RING_LIGHTER_MIN, (
        f"the decline ring prints at {g_sq:.0f}, only {g_sq - darkest:.0f} levels lighter "
        f"than the darkest datum ({darkest:.0f}); under {RING_LIGHTER_MIN} the annotation and "
        f"the mark it rings lay down one ink")
    assert 255 - g_sq >= RING_INK_MIN, (
        f"the decline ring prints at {g_sq:.0f}, within {255 - g_sq:.0f} of the page; at "
        f"{RING_LW} pt the annotation would drop out of an uncoated press")

    L = {lab: lstar(OUTCOME[lab]) for lab in labs}
    d_ring = abs(L["label unresolved"] - L["no verdict"])
    assert d_ring >= RING_PAIR_DL_MIN, (
        f"the two palest marks sit {d_ring:.1f} CIE L* apart (label unresolved "
        f"{L['label unresolved']:.1f}, no verdict {L['no verdict']:.1f}), under the "
        f"{RING_PAIR_DL_MIN:.0f} this panel requires; they are the two palest marks on the "
        f"panel, so a greyscale or protanopic reader is left with the silhouette alone. "
        f"Darken OUTCOME['no verdict']")
    return eff, ext, sep, L


# --------------------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------------------

def feasible_frac(by, t):
    """The share of a stratum's tasks the agent called feasible. The row order's key."""
    return by[t]["feasible"] / sum(by[t].values())


def order_by_feasible(by):
    """Strata by the fraction the agent called feasible, descending; then n, then letter.

    ONE channel, ONE key. Round 2 of the first series sorted on the worst outcome a stratum
    contains, which ranked a correct `biology impossible` below an unresolved label and sank
    the two strata holding the three declined tasks to the bottom.
    """
    return sorted(by, key=lambda t: (-feasible_frac(by, t), -sum(by[t].values()), t))


def check_reads(by, order):
    """The rows fall in the key the title names, read in the one order the blocks are cut from.

    Rounds 1 to 7 laid the strata into three blocks, where a reader could take the row-major
    or the column-major reading and the two had to be asserted separately. This asserts the
    one reading the panel claims: non-increasing in the fraction feasible, so the green
    shortens down the first column and on down the second, and nothing contradicts the order
    the title states. `check_blocks` is what holds the blocks to slices of this sequence, so
    there is still exactly one reading to assert.

    What is NOT claimed is a total rank. Six of the nine positions are a tie broken on n:
    four strata sit at exactly 0.50 and two at 0.333. The title says `ordered by the share`,
    and the row prints the two numbers that share is computed from.
    """
    seq = [feasible_frac(by, t) for t in order]
    bad = [i for i in range(len(seq) - 1) if seq[i + 1] > seq[i] + 1e-9]
    assert not bad, (
        "the column rises at position " + str(bad[0]) + ": "
        + " ".join(f"{x:.2f}" for x in seq)
        + "; the rows are then not ordered by the key the title names")
    ties = sum(1 for i in range(len(seq) - 1) if abs(seq[i + 1] - seq[i]) < 1e-9)
    return seq, ties


def split_blocks(order, n_blocks=None):
    """The ordered strata, cut into ROW_BLOCKS columns of rows, the taller one first.

    The cut is a SLICE of the one order, never a re-sort: the strata run down the left
    column and continue down the right, so the key the caption names still reads from the
    page. Nine rows in two blocks is five and four, and the odd row goes to the LEFT block
    because the left block is the one a reader starts in.
    """
    n_blocks = ROW_BLOCKS if n_blocks is None else n_blocks
    per = -(-len(order) // n_blocks)              # ceiling division
    return [order[i * per:(i + 1) * per] for i in range(n_blocks)]


def check_blocks(order, blocks):
    """The blocks are consecutive slices of the one order, and none of them is empty.

    A reader of two columns of rows can take the down-then-across reading or the
    across-then-down one, and only the first is the panel's. What makes it the first is
    that the blocks are slices: every stratum in the left block ranks above every stratum
    in the right one, so an across reading contradicts the dots it is reading. The gutter
    (`check_gutter`) is what tells the eye to go down before it goes across.
    """
    flat = [t for blk in blocks for t in blk]
    assert flat == list(order), (
        "the blocks do not re-join into the order the rows were sorted into; a block "
        "boundary may not re-rank a stratum")
    assert all(blocks), "a block of rows came out empty"
    depths = [len(b) for b in blocks]
    assert depths == sorted(depths, reverse=True), (
        f"the blocks run {depths} deep; the taller block goes first, or the right-hand "
        f"column runs on under a left-hand column that has stopped")
    return depths


def row_slots(tasks):
    """(task, slot) for one stratum: the ranks best first, then the answers that are not
    ranks, PACKED from the common left edge with no empty column.

    Rounds 4 to 7 left one lattice column blank before the off-rank answers, so that a
    best-first ramp would not read the diamond as its row's worst result. On a nine-row
    lattice that gap is a hole, and a hole on a shared lattice reads as a task whose mark is
    missing -- which is what the independent review saw. The distinction moves to the
    CAPTION, which says the last two verdicts are answers and not lesser grades; the key is
    one line in the loader's own order and has no second dimension to put it in.
    """
    rank = sorted((t for t in tasks if VERDICT_LABEL[t["verdict"]] in RAMP),
                  key=lambda t: (VERDICT_ORDER.index(t["verdict"]), t["id"]))
    off = sorted((t for t in tasks if VERDICT_LABEL[t["verdict"]] in OFF_RAMP),
                 key=lambda t: (VERDICT_ORDER.index(t["verdict"]), t["id"]))
    assert len(rank) + len(off) == len(tasks)
    return [(t, float(j)) for j, t in enumerate(rank + off)]


def text_width_in(fig, s, size, family=None):
    """Rendered width of *s* in inches, so a column is derived and not guessed."""
    kw = {} if family is None else {"fontfamily": family}
    t = fig.text(0, 0, s, fontsize=size, **kw)
    fig.canvas.draw()
    w = t.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


# --------------------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------------------

_GAP = []


def mark_gap(g=None):
    """The white between two marks in a row, in inches. SOLVED, and the panel's unit.

    The pitch, the white between two rows, the white before a count and the gutter between
    two blocks are all written as multiples of this one number, so the whole matrix scales
    from it. `solve_gap` sets it once, before any geometry is derived.
    """
    if g is not None:
        _GAP[:] = [float(g)]
    assert _GAP, "the gap is solved from the measure before any geometry is derived"
    return _GAP[0]


def pitch():
    """Mark centre to mark centre, in inches. One pitch, shared by every row of every block."""
    return DOT_D + mark_gap()


def white_for(g):
    """The white between two rows that a gap of *g* buys, under the floors that hold it."""
    return max(ROW_GAP_MIN, ROW_WHITE_RATIO * g)


def names_width(name_w, tiers):
    """The label column of one block, in inches.

    With CONGRUENT_BLOCKS it is the widest stratum name on the PANEL, so every block
    carries the same label column and column k stands at the same offset in each of them.
    """
    return max(name_w.values()) if CONGRUENT_BLOCKS else max(name_w[t] for t in tiers)


def block_width(names, cols, n_w, g=None):
    """One block: its label column, its lattice, the count of its longest row. In inches.

    With `SHOW_ROW_COUNTS` False the last two terms are zero and the block ends at its
    longest row's last mark.
    """
    g = mark_gap() if g is None else g
    return (names + LABEL_GAP_RATIO * g + (cols - 1) * (DOT_D + g) + DOT_D
            + COUNT_GAP_EFF * g + n_w)


def count_x(last_mark, n_w, g=None):
    """Right edge of the count that follows a row whose last mark is centred at *last_mark*.

    ONE RULE FOR EVERY ROW, long or short, which is what makes the count travel with the
    marks it counts instead of waiting in a column for them. The block is sized on its
    longest row, so this is also the block's right edge when *last_mark* is that row's.

    With `SHOW_ROW_COUNTS` False there is no count and this returns the row's own ink edge.
    """
    g = mark_gap() if g is None else g
    return last_mark + MARK_HALF + COUNT_GAP_EFF * g + n_w


def solve_gap(fixed, coeff, n_rows):
    """The gap: the widest the MEASURE allows, capped by the widest the CEILING allows.

    Rounds 2 to 9 stated this number, because one column of nine rows does not compete for
    width -- six marks are six marks whatever the names do -- so the solve had nothing left
    to solve. The 85 mm of paper beside those rows is what three independent reviews
    reported, one after another.

    Two bounds, and the build prints which one binds:

    * `g_measure` spends the measure exactly. Every horizontal cost that scales with the
      gap is in *coeff* and every fixed one in *fixed*, so it is one division;
    * `g_ceiling` is the widest gap whose row white still fits PANEL_H_MAX_MM. It is found
      by bisection on `vertical` ITSELF, not on a second copy of that arithmetic, so the
      height the layout is solved against is the height the panel is drawn at.

    THE EXCHANGE RATE BETWEEN THEM IS THE FINDING THREE REVIEWS NAMED. A row must group
    before a column (`check_binding`), so a millimetre of white between two marks costs
    BIND_MIN millimetres of white between two rows on every row below it. Stacked nine
    deep that is about two millimetres of panel per millimetre of lattice and the ceiling
    binds at a 31 mm lattice; stacked five deep it is about one, and the MEASURE binds.

    A THIRD BOUND, AND THE ROUND-12 ONE: `g_max`. Spending the measure exactly was the
    right answer while the names set at 8 pt and the rows carried counts, because the
    measure was then the scarce thing. At 6 pt the names are narrower and the counts are
    gone, so the division hands the difference back as white between two marks -- and
    every millimetre of it costs BIND_MIN millimetres on five rows. The cap holds the
    lattice at GAP_MAX_RATIO mark boxes; `layout` gives the leftover to the gutter, which
    is a boundary a reader is meant to see, and `check_gutter` holds its ceiling.
    """
    g_measure = (W - 2 * MARGIN - fixed) / coeff
    g_max = GAP_MAX_RATIO * DOT_D
    lo, hi = 0.004, 4.0
    assert vertical(n_rows, white_for(lo))["h"] * 25.4 <= PANEL_H_MAX_MM, (
        f"{n_rows} rows do not fit the {PANEL_H_MAX_MM:.0f} mm ceiling at any gap at all; "
        f"the mark box or the row count has to come down")
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        if vertical(n_rows, white_for(mid))["h"] * 25.4 <= PANEL_H_MAX_MM:
            lo = mid
        else:
            hi = mid
    return min(g_measure, lo, g_max), g_measure, lo


def congruent_price(name_w, n_w, blocks, cols):
    """What a SHARED dot origin would cost. Re-derived on every build, never argued.

    The review of round 10 asked for `one vertical stack of nine strata with a shared dot
    origin and fixed pitch`. One stack is priced by `check_width_options`. The nearest
    thing two blocks can offer is CONGRUENT blocks: both label columns set to the widest
    stratum name on the panel and both lattices to the widest stratum, so column k stands
    at the same offset inside each block and the two halves are one grid translated twice.

    It is refused, and this is the number that refuses it. Both label columns would be as
    wide as `cross-species (3 human, 1 mouse)`, which is 16 mm wider than the right block's
    own widest name and is paid twice; the measure pays for that out of the gap, and the
    gap is what the GUTTER is a multiple of. The gutter is the one white that tells a
    reader to go down a block before going across, which is the major finding's own
    subject, so a form that buys a shared origin by halving the gutter has traded the
    finding for its symptom.
    """
    names, k, n = max(name_w.values()), max(cols), len(blocks)
    fixed = n * (names + n_w + k * DOT_D)
    coeff = (n * (LABEL_GAP_RATIO + COUNT_GAP_RATIO + k - 1)
             + (n - 1) * BLOCK_GUTTER_RATIO)
    g = (W - 2 * MARGIN - fixed) / coeff
    return dict(g=g, pitch=(DOT_D + g) * 25.4, gutter=BLOCK_GUTTER_RATIO * g * 25.4,
                inner=max(1.0, LABEL_GAP_RATIO, COUNT_GAP_RATIO) * g * 25.4,
                h=vertical(max(len(b) for b in blocks), white_for(g))["h"] * 25.4,
                names=names * 25.4,
                #: What a ringed mark would leave the task beside it. The ring stands
                #: `ring_out` outside its own mark box, so it eats this white from both
                #: sides and it is the first thing a tighter lattice spends.
                ring_white=(g - ring_out()) * 25.4)


def layout(name_w, n_w, parts, blocks, cols):
    """Solve the horizontals: one pitch, ROW_BLOCKS blocks of rows, one legend line.

    Each block carries its own label column, its own lattice and its own count column, and
    the blocks are walked from the left margin with the gutter between them. The gutter
    takes whatever the blocks do not: at the solved gap that is exactly
    BLOCK_GUTTER_RATIO * the white between two marks, and if the height ceiling bound the
    gap first it is more (`check_gutter` holds the ceiling on it).

    The legend is not in the matrix's way and never was since round 7: it runs along the
    foot from the same left margin, and `legend_walk` solves every x on it.
    """
    widths = [block_width(names_width(name_w, tiers), cols[b], n_w)
              for b, tiers in enumerate(blocks)]
    spare = (W - 2 * MARGIN) - sum(widths)
    gutter = spare / (len(blocks) - 1) if len(blocks) > 1 else 0.0
    out, x, g = [], MARGIN, mark_gap()
    for b, tiers in enumerate(blocks):
        names = names_width(name_w, tiers)
        x_name = x + names                        # right edge of the label column
        dot0 = x_name + LABEL_GAP_RATIO * g + MARK_HALF
        last = dot0 + (cols[b] - 1) * pitch()     # centre of the last lattice column
        #: Where the count of the block's LONGEST row lands, which is what the block is
        #: sized on. Every shorter row sets its own count COUNT_GAP_RATIO whites after its
        #: own last mark, so `x_n` is a bound and not a column (`check_count_binds`).
        x_n = right = count_x(last, n_w)
        out.append(dict(x0=x, x_name=x_name, dot0=dot0, last=last, x_n=x_n, right=right,
                        cols=cols[b], w=widths[b], tiers=list(tiers)))
        x = right + gutter
    walk = legend_walk(parts)
    return dict(blocks=out, gutter=gutter, body=sum(widths) + gutter * (len(blocks) - 1),
                n_w=n_w, x0=MARGIN, x_n=out[-1]["right"], dot0=out[0]["dot0"],
                walk=walk, key_end=walk["end"], key_right=W - MARGIN)


def legend_walk(parts):
    """Every x on the ONE legend line, walked from the left margin. Nothing is guessed.

    The line reads in the order the panel's two questions were asked: the phrase that
    governs the verdicts, the five verdict keys in the loader's own order, the phrase that
    governs the action, the ring. Each key is a glyph box of DOT_D and its own words
    KEY_TEXT_GAP later; the whites between the parts rise with the size of the boundary
    they carry (`check_legend_row`).

    The ring is the one glyph whose ink leaves its box, by `ring_out` on each side. It is
    not shifted for that: it sits on the same box every other glyph sits on, so the line's
    glyph spacing stays even, and the overhang falls into KEY_PHRASE_GAP on its left and
    KEY_TEXT_GAP on its right, which `check_key_ring_clear` measures.
    """
    labels = RAMP + OFF_RAMP
    x = MARGIN
    phrase = {}
    glyph = {}
    text = {}
    phrase[PROV] = x
    x += parts["prov"] + KEY_PHRASE_GAP
    for i, label in enumerate(labels):
        glyph[label] = x
        text[label] = x + DOT_D + KEY_TEXT_GAP
        x += parts["w"][label] + (KEY_ITEM_GAP if i < len(labels) - 1 else KEY_AXIS_GAP)
    phrase[ACTION] = x
    x += parts["action"] + KEY_PHRASE_GAP
    glyph["declined"] = x
    text["declined"] = x + DOT_D + KEY_TEXT_GAP
    x += parts["ring"]
    return dict(phrase=phrase, glyph=glyph, text=text, end=x,
                ink_end=x, ink_start=MARGIN)


_MAX_SLOTS = []


def max_slots(n=None):
    """The largest stratum, in tasks. The lattice is this many columns wide on every row."""
    if n is not None:
        _MAX_SLOTS[:] = [n]
    assert _MAX_SLOTS, "the lattice width is set from the data before the layout is solved"
    return _MAX_SLOTS[0]


def check_matrix_fits(geom):
    """Every block runs left to right in the order a row is read, and inside the margins."""
    x = MARGIN
    for b in geom["blocks"]:
        order = [b["x0"], b["x_name"], b["dot0"], b["x_n"]]
        assert x <= order[0] and order == sorted(order) and len(set(order)) == len(order), (
            "the horizontals are out of order: "
            + " ".join(f"{v:.2f}" for v in order))
        assert b["right"] <= W - MARGIN + 1e-9, (
            f"a block ends at {b['right']:.2f} in, past the {W - MARGIN:.2f} in margin")
        x = b["right"]
    return (geom["x_n"] - MARGIN) / (W - 2 * MARGIN)


def check_gutter(geom):
    """The white between two blocks is the largest in the matrix, and not a hole.

    Two blocks of rows on one line of the page will read as one nine-column row unless the
    white between them beats every white inside a row -- the lattice's own, the one before
    a count, the one after a name. That is the floor. The ceiling matters too: the gutter
    takes whatever the blocks leave, so a run in which the HEIGHT ceiling bound the gap
    first would widen it without limit, and past BLOCK_GUTTER_MAX the two blocks stop
    reading as one matrix and start reading as two panels.
    """
    if len(geom["blocks"]) < 2:
        return 0.0, 0.0
    g, gut = mark_gap(), geom["gutter"]
    inner = max(g, LABEL_GAP_RATIO * g, COUNT_GAP_RATIO * g)
    assert gut >= BLOCK_GUTTER_MIN * g and gut > inner, (
        f"the gutter between two blocks is {gut * 25.4:.2f} mm against {inner * 25.4:.2f} mm "
        f"for the widest white inside a row; the two blocks would read as one row of "
        f"{sum(b['cols'] for b in geom['blocks'])} marks. Raise BLOCK_GUTTER_RATIO")
    assert gut <= BLOCK_GUTTER_MAX * g, (
        f"the gutter is {gut / g:.1f}x the white between two marks, over the "
        f"{BLOCK_GUTTER_MAX:.1f}x two blocks of one matrix may stand apart; the height "
        f"ceiling bound the gap and the leftover has nowhere to go. Spend it on DOT_D")
    return gut, gut / g


def check_one_line_fits(geom):
    """The brief's ONE legend row fits the measure, with the ring's overhang counted.

    `briefs/fig2a.txt`: `Row label left, dots, n right, one frameless legend row beneath`.
    Rounds 2 to 6 held the opposite assertion -- that the row could NOT be set -- because at
    `Agent verdict` / `Agent action` and 7.5 pt it needed 7.93 in of a 6.51 in measure. That
    assertion was true of the type it measured and it is the type that changed: one word per
    governing phrase, no pooled counts and 7 pt bring the line inside the measure, so the
    departure the old check documented is over and the check inverts.

    IT CAN STILL FAIL, which is the point, and round 9 spent most of what it had. A verdict
    renamed in the loader, a pooled count put back on a key, the SECOND governing phrase
    given its adjective, or KEY_PT raised half a point each put the line past the margin:
    `Agent action` overruns by 2.4 mm, 7.5 pt by 3.1, and 8 pt by 10.4. The fix is never to
    re-spell a verdict (`legend_keys` refuses it): cut a word that earns less, or break the
    line on the AXIS and pay the second line's height.
    """
    measure = W - 2 * MARGIN
    end = geom["walk"]["end"] + ring_out()        # the ring is the line's last ink
    assert end <= W - MARGIN + 1e-9, (
        f"the legend row ends at {end:.3f} in, past the {W - MARGIN:.3f} in margin by "
        f"{(end - (W - MARGIN)) * 25.4:.2f} mm. The brief asks for ONE row beneath the "
        f"matrix and it no longer fits at {KEY_PT} pt: drop a word from a governing phrase, "
        f"tighten KEY_ITEM_GAP, or break the row on the axis and pay the height")
    return end - MARGIN, measure


def legend_line_end(fig, prov, action, pt):
    """Where a one-line key ending in the ring's label would end, in inches.

    `legend_walk` solves the line the panel DRAWS. This solves the line a PROPOSAL would
    draw, from the same constants and the same measured type, so a round that asks for a
    word back or a point more gets an answer in millimetres instead of an opinion.
    """
    labels = RAMP + OFF_RAMP
    x = MARGIN + text_width_in(fig, prov, pt, family=EMPH_CHAIN) + KEY_PHRASE_GAP
    for i, label in enumerate(labels):
        x += (DOT_D + KEY_TEXT_GAP + text_width_in(fig, label, pt)
              + (KEY_ITEM_GAP if i < len(labels) - 1 else KEY_AXIS_GAP))
    x += (text_width_in(fig, action, pt, family=EMPH_CHAIN) + KEY_PHRASE_GAP
          + DOT_D + KEY_TEXT_GAP + text_width_in(fig, decline_key(), pt))
    return x + ring_out()


def legend_price(fig, geom):
    """What each proposal on the legend line costs the measure. Printed, never assumed.

    THREE CONSECUTIVE REVIEWS HAVE ASKED FOR MORE WORDS AND MORE TYPE ON THIS LINE, and
    the answers are not opinions: the line is 170 mm minus two margins, and every word on
    it is measured. Round 9 was asked for `Agent verdict` (a major finding, taken) and for
    at least 8 pt (a minor one, refused); `Agent action` is the symmetric phrase the first
    change makes a reader expect. All three are re-derived here on every build.

    The first row RECONCILES this arithmetic with `legend_walk`, which is the function
    that actually places the glyphs. Two derivations of one quantity that disagree mean
    one of them is wrong, and this is the cheaper way to find out than a render.
    """
    rows = {
        "as drawn": (PROV, ACTION, KEY_PT),
        "+ `Agent action`": (PROV, f"Agent {ACTION.lower()}", KEY_PT),
        "at 7.5 pt": (PROV, ACTION, 7.5),
        "at 8 pt": (PROV, ACTION, 8.0),
        "at 8 pt, no `Agent`": (PROV.split()[-1].capitalize(), ACTION, 8.0),
    }
    out = {k: legend_line_end(fig, *v) for k, v in rows.items()}
    drawn = geom["walk"]["end"] + ring_out()
    assert abs(out["as drawn"] - drawn) < 1e-9, (
        f"`legend_price` makes the drawn line end at {out['as drawn']:.4f} in and "
        f"`legend_walk` at {drawn:.4f}; the two derivations of one line disagree, so every "
        f"cost printed beside them is a number for a line the panel does not set")
    return {k: (x, (x - (W - MARGIN)) * 25.4) for k, x in out.items()}


def check_fixed_width():
    """The panel is EXACTLY the page, which is why `crop and scale` is not on the table.

    Three reviews running have proposed cropping the paper to the right of the matrix and
    scaling what is left to 170 mm. `check_width_options` prices the type that produces.
    This is the harder answer: `assemble.py` places each panel at x = 0 on a 170 mm page
    and checks every panel's width against WIDTH_TOL = 1 pt, drawing nothing and scaling
    nothing. A panel narrower than the page is rejected by the assembler, and a panel
    scaled to the page is a panel whose type no longer matches panels b and c. The crop
    is not a trade this panel can make; it is a trade the FIGURE would have to make, for
    all three panels at once.
    """
    mm = W * 25.4
    assert abs(mm - 170.0) < 25.4 / 72.0, (
        f"the panel is {mm:.2f} mm wide and assemble.py composes 170 mm pages with a 1 pt "
        f"tolerance; it would reject this panel. Nothing here may narrow the panel: a crop "
        f"is a decision for all three panels of Figure 2 together")
    return mm


def check_key_ring_clear(parts):
    """The action key's ring leaves white on all three sides it has a neighbour on.

    The ring is the one glyph in the key that reaches outside its own mark box. On ONE
    LINE its neighbours are the `Action` phrase to its left, its own words to the right,
    and the panel's right margin after those words; the margin is `check_one_line_fits`'s
    and the other two are here. Round 5 dodged the second by shifting that whole key right
    by the ring's overhang, which took its label out of line with the keys beside it. The
    glyph stays on the line's own spacing and the two whites carry the clearance instead.

    `check_binding` cannot see any of this: it holds the ring against the MATRIX's whites,
    and the legend has its own. The white ABOVE the ring, to the matrix's lowest ink, is
    `check_legend_row`'s.

    Returns the measured whites, in millimetres.
    """
    gaps = {
        "its own words": KEY_TEXT_GAP - ring_out(),
        "the phrase beside it": KEY_PHRASE_GAP - ring_out(),
    }
    for what, gap in gaps.items():
        assert gap >= RING_CLEAR_MIN / 25.4, (
            f"the action key's ring comes within {gap * 25.4:.3f} mm of {what}, under the "
            f"{RING_CLEAR_MIN:.2f} mm floor; the panel's one honesty annotation would weld "
            f"to its own neighbour inside the key. Raise the white it ran out of")
    #: The ring is wider than a mark, so the key it sits on is wider than the arithmetic
    #: that sizes the other five, and `layout` takes the widest of all six.
    assert parts["ring"] > DOT_D + KEY_TEXT_GAP, "the ring key measured narrower than a glyph"
    return {k: v * 25.4 for k, v in gaps.items()}


def block_spans(geom):
    """What the legend spans and what the matrix spans, as fractions of the measure.

    THIS ASSERTS NOTHING, AND THAT IS A DECISION. Round 3 wrote the leftover width into a
    floor -- the key had to reach across the measure or the build failed -- and the key
    obliged by stretching across the page, which two later reviews then reported as the
    panel's worst feature. A floor on how much of a page a LEGEND covers is an instruction
    to inflate the legend, so the two numbers are measured, printed on every build and
    weighed by a reader.

    The legend's span is not a choice in any case: `check_one_line_fits` holds the only
    bound that is one, and the line is as short as 78 characters of verdict name can be
    set at the type floor.
    """
    measure = W - 2 * MARGIN
    return (geom["key_end"] - MARGIN) / measure, geom["body"] / measure


def check_width_options(geom, v, n_rows, n_strata, g_measure, g_ceiling):
    """Price the forms, and price the one the review keeps asking for. Nothing is asserted.

    Four consecutive reviews have reported the paper beside the matrix, and the fourth
    named the fix: widen the pitch until the rows spread across the panel. The arithmetic
    that answers it lives here rather than in a comment, so a round that changes the type,
    the mark box or the row count re-derives it instead of quoting it.

    * THE EXCHANGE RATE, `mm_per_mm`: millimetres of panel height per millimetre of lattice
      width, at the current mark box and row count. A row must group before a column, so
      widening the lattice widens the white between two rows under every row below it.
    * ONE COLUMN OF ROWS, which is what rounds 2 to 9 set: `h_one_col` is the panel that
      form makes at the gap the measure would spend, and `lat_one_col` the lattice the
      75 mm ceiling leaves it. That pair is the whole reason the form changed.
    * WHICH BOUND BINDS at ROW_BLOCKS columns: `g_measure` is the gap the measure can pay
      for and `g_ceiling` the gap the ceiling allows. The layout takes the smaller and the
      build prints both, so the next round reads which one it is arguing with.
    """
    measure = W - 2 * MARGIN
    cols = max_slots()
    lat = (cols - 1) * pitch() + DOT_D

    def rate(depth):
        """mm of panel per mm of lattice, at *depth* rows. Off `vertical`, not written out.

        The white is taken UNFLOORED here, because ROW_GAP_MIN is insurance against a
        collapsed gap and not the rule a reader sees; where the floor is what is holding
        the rows apart the rate is zero and says nothing.
        """
        d = 0.01
        return ((vertical(depth, ROW_WHITE_RATIO * (mark_gap() + d))["h"]
                 - vertical(depth, ROW_WHITE_RATIO * mark_gap())["h"]) / (d * (cols - 1)))

    #: The form rounds 2 to 9 set: every stratum in ONE column of rows. At this pitch that
    #: is `h_one_col` of panel; `h_one_col_min` is what the same column costs at the
    #: tightest white any gap can buy, which is the number that says whether the form fits
    #: the ceiling AT ALL at this mark box.
    return dict(lat=lat * 25.4, mm_per_mm=rate(n_rows), mm_per_mm_one_col=rate(n_strata),
                h_one_col=vertical(n_strata, white_for(g_measure))["h"] * 25.4,
                h_one_col_min=vertical(n_strata, white_for(0.0))["h"] * 25.4,
                g_measure=g_measure, g_ceiling=g_ceiling,
                binds="the measure" if g_measure <= g_ceiling else "the height ceiling",
                spare=max(0.0, measure - geom["body"]))


def check_height(v):
    """The panel fits its share of the page.

    Figure 2 stacks three panels on one 225 mm page, so this one may take PANEL_H_MAX_MM.
    Rounds 3 and 5 spent 13.8 mm of it on a two-line key under the matrix and the figure
    summed past a page. Round 7 spends 9.3 mm on a one-line key in the same place, which is
    what the brief asks for and what the round-6 review asked for, and takes 1.8 mm back
    off the rows and the bottom pad. Round 8 gave 0.6 mm of that away again, to the figures
    in the count column's header, and the panel stood at 74.6 mm.

    IT WAS THE BINDING CONSTRAINT UNTIL ROUND 10, and that is why the matrix could not be
    widened: six marks on NINE stacked rows at a wider pitch need a row gap to match
    (`check_binding`), and nine such rows do not fit. Cut to two blocks of five and four,
    the measure binds instead and the panel comes in 14 mm under this ceiling, with the
    0.6 mm back as well (two count columns carry no total, so the header is an x-height
    letter again). `solve_gap` holds the ceiling from the other side: it will not solve a
    gap that overruns it. This still fails on a larger mark box, a looser row or a second
    legend line.
    """
    mm = v["h"] * 25.4
    assert mm <= PANEL_H_MAX_MM, (
        f"the panel is {mm:.1f} mm tall, over the {PANEL_H_MAX_MM:.0f} mm one of Figure 2's "
        f"three panels may take; the three would then not fit a 225 mm page")
    return mm


def vertical(n_rows, white=None):
    """Solve every vertical from the white between two marks. The height is a sum of its rows.

    *n_rows* is the TALLEST block's rows, not the benchmark's strata: the blocks share one
    set of row baselines, so the stack is as deep as the deepest of them. *white* lets
    `solve_gap` and `check_width_options` ask what a gap that is not the panel's own would
    cost, which is how the two bounds and the one-column form are priced from this same
    function instead of from a copy of it.

    Every gap is written as a multiple of the white beside it, so the whole stack scales with
    one number. The mark box is the same whether or not a run declined, so the white a reader
    sees between two rows is the same on every pair; what a ringed mark adds is measured in
    `check_binding` and paid for at the bottom of the matrix.

    WHAT THE LEGEND ROW COSTS. One line of glyphs under the nine rows, on its own centre,
    KEY_ROW_GAP_RATIO whites below the matrix's lowest ink. Its tallest glyph is the ring,
    whose ink reaches `ring_out` past the mark box on both sides, so the line is
    DOT_D + 2 * ring_out of panel and the break above it is the rest. Rounds 3 and 5 set
    the key under the matrix on TWO lines and paid 13.8 mm; one line pays 9.3 mm, and
    ROW_WHITE_RATIO and BOTTOM_PAD give 1.8 mm of that back.
    """
    white = white_for(mark_gap()) if white is None else white
    row = DOT_D + white
    #: The title's lowest ink, and the first mark box TITLE_CLEAR_RATIO whites under it.
    #: Rounds 1 to 10 stood a count header in this gap and paid for its ink; round 11's
    #: counts follow their own rows and have no column to head, so the gap is plain paper
    #: and `check_title_clear` measures the title's own box against the first mark box.
    title_ink = TITLE_BASE + TITLE_DESCENT
    rows_top = title_ink + TITLE_CLEAR_RATIO * white - white / 2
    last_y = rows_top + row * (n_rows - 0.5)      # centre of the last row
    #: The matrix's lowest ink is a RINGED mark: the deepest block's last row is
    #: `cross-species`, which holds X2, and the ring is the only ink that leaves the mark
    #: box. The clearance is reserved on the last row whether or not it carries a ring, so
    #: a re-sort that moves the three declines cannot bring the legend up into one.
    rows_ink = last_y + MARK_HALF + ring_out()
    first_y = rows_top + row * 0.5                # centre of the first row
    key_gap = KEY_ROW_GAP_RATIO * white
    key_y = rows_ink + key_gap + ring_out() + MARK_HALF    # the legend line's own centre
    key_top = key_y - MARK_HALF - ring_out()
    key_ink = key_y + MARK_HALF + ring_out()
    return dict(row=row, white=white, rows_top=rows_top, title_ink=title_ink,
                marks_top=rows_top + white / 2,
                last_y=last_y, rows_ink=rows_ink, first_y=first_y, key_y=key_y,
                key_gap=key_gap, key_top=key_top, key_ink=key_ink,
                key_h=key_ink - key_top, rows_h=rows_ink - (first_y - MARK_HALF),
                h=key_ink + BOTTOM_PAD)


def check_binding(v):
    """Every mark's nearest neighbour is in its OWN row. On every mark, not on most.

    Proximity decides what a reader groups, and this panel asks the eye to work along a row of
    2 to 6 tasks before stepping down. The ringed marks are the binding case: the ring eats
    into both whites, and it eats more out of the horizontal one.
    """
    white_x, white_y = mark_gap(), v["white"]
    assert white_y >= BIND_MIN * white_x, (
        f"the white between two rows is {white_y:.3f} in and the white between two marks "
        f"{white_x:.3f} in, {white_y / white_x:.2f}x, under the {BIND_MIN:.2f}x a row needs "
        f"to group before a column; raise ROW_WHITE_RATIO")
    out = ring_out()
    assert white_y - out >= BIND_MIN * (white_x - out), (
        f"a ringed mark leaves {(white_y - out) * 25.4:.2f} mm to the row below and "
        f"{(white_x - out) * 25.4:.2f} mm to the mark beside it, under the {BIND_MIN:.2f}x a "
        f"row needs to group before a column; lower RING_PAD or raise ROW_WHITE_RATIO")
    assert white_x - out > 0.02, (
        f"a ringed mark leaves {(white_x - out) * 25.4:.2f} mm to the mark beside it; the "
        f"annotation and the next task would read as one glyph. Lower RING_PAD")
    return white_x, white_y, white_y / white_x, (white_y - out) / (white_x - out)


#: Where a decline ring is involved, the row must still group FIRST, but the annotation is
#: allowed to close the gap towards parity rather than hold BIND_MIN. The ring is not a
#: datum, and a reader who pairs two ringed marks down a column has paired two declines,
#: which is true. The floor is that the pairing may not INVERT: the tightest vertical white
#: on the panel may not fall under the tightest horizontal one. Holding BIND_MIN here
#: instead needs ROW_WHITE_RATIO 1.49, which `vertical` prices at 2.9 mm of panel out of a
#: page `figure_height_mm` reads and three panels share.
RING_BIND_MIN = 1.00


def check_binding_drawn(geom, v, slots):
    """The same question as `check_binding`, asked of the marks the panel actually DREW.

    `check_binding` is solved from the ratios, before the layout exists, and it prices ONE
    ring against ONE plain mark. The page has a case it cannot see: two ringed marks in the
    same lattice column of two adjacent rows, where the vertical white loses `ring_out`
    TWICE and the horizontal white loses it once. A 600 dpi read of the round-11 render
    found that pair -- `false premise` and `specificity` both decline in column 3 -- at
    2.14 mm vertically against 2.04 mm horizontally. The ratio check passed it; the render
    showed a tie, and a reader who pairs two rings down a column has stopped reading either
    row.

    This walks the drawn marks and measures edge to edge with each mark's own ring
    counted. It holds BIND_MIN on the pairs with no ring in them and RING_BIND_MIN on the
    tightest pair of any kind, because BIND_MIN on the ringed pair costs ROW_WHITE_RATIO
    1.49 and 2.9 mm out of a page height three panels share. It can fail on
    RING_PAD, RING_LW, DOT_D, the pitch or ROW_WHITE_RATIO, which is every constant that
    moves either white: at 1.30 the pair inverts and this fires.
    """
    out, row_h = ring_out(), v["row"]

    def ext(task):
        """Half the ink a mark lays down along one axis, its annotation included."""
        return MARK_HALF + (out if task["id"] in DECLINED else 0.0)

    def ringed(*tasks):
        return any(t["id"] in DECLINED for t in tasks)

    w = {("row", False): [], ("row", True): [], ("col", False): [], ("col", True): []}
    for blk in geom["blocks"]:
        at = [{int(s): t for t, s in slots[k]} for k in blk["tiers"]]
        for i, marks in enumerate(at):
            for c, t in marks.items():
                if c + 1 in marks:
                    o = marks[c + 1]
                    w[("row", ringed(t, o))].append(pitch() - ext(t) - ext(o))
                if i + 1 < len(at) and c in at[i + 1]:
                    o = at[i + 1][c]
                    w[("col", ringed(t, o))].append(row_h - ext(t) - ext(o))
    mm = {k: min(v_) * 25.4 for k, v_ in w.items() if v_}
    plain_row, plain_col = mm[("row", False)], mm[("col", False)]
    assert plain_col >= BIND_MIN * plain_row - 1e-9, (
        f"two plain marks stand {plain_col:.2f} mm apart down a column and {plain_row:.2f} "
        f"mm along a row, {plain_col / plain_row:.2f}x, under the {BIND_MIN:.2f}x a row "
        f"needs to group before a column; raise ROW_WHITE_RATIO")
    tight_row = min(v_ for k, v_ in mm.items() if k[0] == "row")
    tight_col = min(v_ for k, v_ in mm.items() if k[0] == "col")
    assert tight_col >= RING_BIND_MIN * tight_row - 1e-9, (
        f"the tightest white on the panel runs DOWN a column ({tight_col:.2f} mm) rather "
        f"than along a row ({tight_row:.2f} mm). Two ringed marks in one lattice column "
        f"lose the ring's overhang twice where a ringed mark and its neighbour lose it "
        f"once, so a reader would pair the declines down the page before reading either "
        f"row. Raise ROW_WHITE_RATIO to {bind_ratio(tight_row) + 0.01:.2f} -- which is "
        f"{BIND_MIN:.2f}x and costs Figure 2 its page -- or lower RING_PAD")
    return mm, tight_row, tight_col


#: What `assemble.py` puts between two panels and round the page, in millimetres, and the
#: page Figure 2 has to fit. They are its defaults; `figure_height_mm` reconciles against
#: the panels on disk rather than against a number quoted from a stale assembled PDF.
FIG_GAP_MM, FIG_MARGIN_MM, FIG_PAGE_MM = 2.0, 1.0, 235.0
SIBLINGS = ("panel_fig2b", "panel_fig2c")


def figure_height_mm(h_in):
    """Figure 2's page height, with THIS panel at *h_in*, read off the sibling panel PDFs.

    PANEL a's HEIGHT IS NOT ITS OWN TO SPEND. Three panels share one page, and this panel's
    ceiling (PANEL_H_MAX_MM) is a third of it rather than the constraint that binds: panel b
    is a 15-item matrix and takes what it takes. The figure total is what decides whether
    3 mm of row white is affordable, so the build reads the siblings every time instead of
    quoting a number that was true of a render nobody has rebuilt.

    Returns (page height, the siblings it could read), or (None, ()) if it could read none.
    The build must not fail because a sibling has not been built yet.
    """
    import os
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, ()
    figs = os.path.dirname(OUT)
    got = {}
    for stem in SIBLINGS:
        path = os.path.join(figs, stem + ".pdf")
        try:
            got[stem] = float(PdfReader(path).pages[0].mediabox.height) / 72.0 * 25.4
        except Exception:
            pass
    if len(got) < len(SIBLINGS):
        return None, tuple(got)
    n = len(got) + 1
    page = (2 * FIG_MARGIN_MM + h_in * 25.4 + sum(got.values())
            + FIG_GAP_MM * (n - 1))
    return page, tuple(f"{k[-1]} {v:.1f}" for k, v in sorted(got.items()))


def bind_ratio(tight_row_mm):
    """The ROW_WHITE_RATIO at which even two stacked rings would hold BIND_MIN.

    The vertical white loses `ring_out` at BOTH ends of a stacked pair, so the white the
    rows need is the horizontal white times BIND_MIN plus two overhangs -- and the ratio is
    that white over the one the lattice is spending between two marks.
    """
    return (BIND_MIN * tight_row_mm / 25.4 + 2 * ring_out()) / mark_gap()


# --------------------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------------------

def draw_title(fig, ax, n_tasks, n_strata):
    """The finding, on one line: what the benchmark IS, and what the row order says.

    Round 1 led with `the agent recorded a design for 18 of 34 tasks`. The independent review
    read that as a demonstrated success rate on a panel whose colours are the agent's own
    self-assessment, which is exactly the misreading the sentence was written to prevent. A
    headline number the panel cannot support is worse than no headline number. Since round 8
    the 18 is in the caption, under its attribution; since round 9 the phrase `Agent verdict`
    governs the key, so the attribution is on the panel at the point where a reader decodes
    a green disc.

    What is left is what the panel can support from the page: the benchmark's size and
    authorship, which results.tex states.

    ROUND 2 ALSO NAMED THE SORT KEY HERE, and round 3 cut that clause. It ran
    `9 strata ordered by the share the agent called feasible` and spent most of the top edge
    of a 170 mm panel describing a PROCEDURE, which the sorted dots already show and which
    the caption states in the same words. A title is for the finding; the rendering goes in
    the caption, and the caption line this script prints carries it.
    """
    head = f"{NAME['bench']}: {n_tasks} expert-authored tasks across {n_strata} strata"
    ax.text(TITLE_X, TITLE_BASE, head, fontsize=TITLE_PT, color=STRUCT["text"],
            fontfamily=EMPH_CHAIN, ha="left", va="baseline")
    head_end = TITLE_X + text_width_in(fig, head, TITLE_PT, family=EMPH_CHAIN)
    assert head_end <= W - MARGIN, (
        f"the title ends at {head_end:.3f} in, past the {W - MARGIN:.3f} in margin; shorten it")
    return head, head_end


def check_title_clear(fig, ax, v):
    """The title's lowest ink stands clear of the first row's marks.

    It measures the LAYOUT box rather than the ink, which is the conservative reading -- a box
    is taller than the glyphs inside it, so a build that passes has at least this much white
    on the page.

    ROUND 11 MEASURES TO THE MARK BOX, not to a count header's baseline. The header is gone
    with the count column, so the title's neighbour below is the first row of the matrix,
    and the white between them is what says the title is not a row. The title's gap uses
    TITLE_CLEAR_RATIO = 1.50 row whites; the legend's gap below the matrix uses
    KEY_ROW_GAP_RATIO = 1.15 row whites.
    """
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    texts = [t for t in ax.texts if t.get_va() == "baseline"]
    assert len(texts) == 1, f"expected the title alone, found {len(texts)}"
    #: `get_window_extent` is display space, where y runs UP from the bottom of the figure;
    #: every other vertical on this panel runs DOWN from the top, as `ax_at` measures.
    box = texts[0].get_window_extent(renderer=rend)
    base_in = fig.get_figheight() - box.y0 / fig.dpi
    clear = v["marks_top"] - base_in
    assert clear >= TITLE_CLEAR_RATIO * v["white"] - 0.005, (
        f"the title's box clears the first row's marks by {clear * 25.4:.2f} mm, under the "
        f"{TITLE_CLEAR_RATIO * v['white'] * 25.4:.2f} mm this panel holds the title off the "
        f"matrix by ({TITLE_CLEAR_RATIO:.2f} x the {v['white'] * 25.4:.2f} mm between two "
        f"rows); raise TITLE_DESCENT")
    assert TITLE_CLEAR_RATIO >= KEY_ROW_GAP_MIN, (
        f"the title stands {TITLE_CLEAR_RATIO:.2f} whites off the matrix and the legend "
        f"{KEY_ROW_GAP_RATIO:.2f}, against the {KEY_ROW_GAP_MIN:.2f} either needs; at less "
        f"than that a reader takes the title for the first row's label")
    return clear


def draw_rows(ax, order, slots, labels, counts, geom, v):
    """A stratum's name, how many tasks it holds, and the tasks. Block by block.

    The name is right-aligned, so it stands in one column over its block's rows. The count
    is NOT in a column: it is set COUNT_GAP_RATIO whites after the row's OWN last mark,
    wherever that falls, which is what COUNT_AT_ROW_END buys and what the brief asks for.
    Every block shares the row baselines and the pitch; what differs between them is the
    label column's width and the number of lattice columns, which is the widest stratum IN
    THAT BLOCK.

    Returns, per stratum, the right edge of its last mark and the right edge of its count:
    the two positions `check_count_binds` measures the panel's whites from.
    """
    ends, count_at = {}, {}
    for blk in geom["blocks"]:
        for i, t in enumerate(blk["tiers"]):
            y = v["rows_top"] + v["row"] * (i + 0.5)
            ax.text(blk["x_name"], y, labels[t], fontsize=ROW_PT, color=STRUCT["text"],
                    ha="right", va="center")
            last = blk["dot0"]
            for task, slot in slots[t]:
                x = blk["dot0"] + slot * pitch()
                draw_mark(ax, x, y, VERDICT_LABEL[task["verdict"]])
                if task["id"] in DECLINED:
                    decline_ring(ax, x, y)
                last = max(last, x)
            #: The count is set in the SAME ink as the stratum name. It was STRUCT["muted"]
            #: through round 2 and the review could not read it: the denominator is the one
            #: number that tells a reader nine strata of 2 to 6 tasks cannot each carry a
            #: proportion, so it is not chrome and it does not print like chrome.
            x_n = count_x(last, geom["n_w"])
            if SHOW_ROW_COUNTS:
                ax.text(x_n, y, str(counts[t]), fontsize=ROW_PT, color=STRUCT["text"],
                        ha="right", va="center")
                count_at[t] = x_n
            ends[t] = last + MARK_HALF
            assert ends[t] <= blk["last"] + MARK_HALF + 1e-9, (
                f"row {t} runs past its block's last lattice column; the layout sized that "
                f"block on {blk['cols']} tasks")
            assert x_n <= blk["x_n"] + 1e-9, (
                f"row {t} sets its count at {x_n:.3f} in, past the {blk['x_n']:.3f} in its "
                f"block was sized to; `block_width` pays for the block's LONGEST row and "
                f"no row may run beyond it")
    return ends, count_at


def check_count_binds(geom, ends, count_at, n_w):
    """Every count is nearer the marks it counts than anything else on the page.

    THIS IS THE ASSERTION THAT REPLACES THE COUNT COLUMN, and it is measured from the
    positions the rows were DRAWN at, not from the ratios the layout was solved from --
    two derivations of one quantity, which is the cheapest bug detector available.

    What it holds, per row:

    * the white from the row's last mark to its own count is COUNT_GAP_RATIO whites, the
      same on every row whatever the row's length;
    * the white from that count to the next block's nearest ink is larger. It is the
      gutter plus whatever lattice columns the row did not use, so a SHORT row buys more
      clearance than a long one -- the opposite of the fixed column, where a short row's
      count stood 24 mm from its own marks and 15 mm from the next block's name.

    The LAST block's rows have no next block. Their counts are measured against the right
    margin and not compared, because the longest of them ends exactly on it: the block is
    what `solve_gap` spends the measure out to.

    It can fail. COUNT_GAP_RATIO over BLOCK_GUTTER_RATIO inverts the second margin on the
    longest row of every block but the last, and `main` holds those two ratios apart for
    the same reason.
    """
    nxt = {}
    for b, blk in enumerate(geom["blocks"][:-1]):
        #: The next block's nearest possible ink is the LEFT edge of its widest row label,
        #: which is where its label column starts.
        start = geom["blocks"][b + 1]["x0"]
        for t in blk["tiers"]:
            nxt[t] = start
    #: ROUND 12 DRAWS NO COUNT, so there is no numeral to bind to its own row. What is left
    #: to hold is the other half of the same reading: a row's LAST MARK must stand nearer
    #: the marks beside it than the next block's name stands to it, or the two blocks read
    #: as one nine-column row. It is measured from the drawn mark edges, as the count was.
    if not SHOW_ROW_COUNTS:
        assert not count_at, "no count is drawn, so no count position may be recorded"
        gaps = {t: nxt[t] - ends[t] for t in ends if t in nxt}
        for t, d in gaps.items():
            assert d > mark_gap(), (
                f"row {t} ends {d * 25.4:.2f} mm before the next block's name against "
                f"{mark_gap() * 25.4:.2f} mm between two of its own marks; a reader groups "
                f"on proximity, so the next stratum's name would read as this row's end. "
                f"Raise BLOCK_GUTTER_RATIO")
        return 0.0, min(gaps.values()) * 25.4, max(gaps.values()) * 25.4
    own, away = {}, {}
    for blk in geom["blocks"]:
        for t in blk["tiers"]:
            own[t] = count_at[t] - n_w - ends[t]
            assert own[t] > 0, (
                f"row {t} sets its count {own[t] * 25.4:.2f} mm from its own last mark; a "
                f"count that overlaps the lattice is another mark")
            assert count_at[t] <= W - MARGIN + 1e-9, (
                f"row {t} sets its count at {count_at[t]:.3f} in, past the "
                f"{W - MARGIN:.3f} in margin")
            #: The LAST block's rows have no next block, so their count's only neighbour on
            #: the right is the page. They are measured, printed and not compared.
            if t not in nxt:
                continue
            away[t] = nxt[t] - count_at[t]
            assert away[t] > own[t], (
                f"row {t}'s count stands {own[t] * 25.4:.2f} mm from its own marks and "
                f"{away[t] * 25.4:.2f} mm from the next block; a reader groups on "
                f"proximity, so it would count the wrong row. Raise BLOCK_GUTTER_RATIO or "
                f"lower COUNT_GAP_RATIO")
    spread = max(own.values()) - min(own.values())
    assert spread < 1e-9, (
        f"the white from a row's marks to its own count runs {min(own.values()) * 25.4:.2f} "
        f"to {max(own.values()) * 25.4:.2f} mm across the nine rows; one rule sets every "
        f"one of them (`count_x`), so the two cannot differ")
    return min(own.values()) * 25.4, min(away.values()) * 25.4, max(away.values()) * 25.4


def legend_keys(counts):
    """The five key strings: the verdict the LOADER names, and NOTHING else.

    ROUND 8 TOOK THE POOLED COUNTS OUT OF THE KEY. Rounds 1 to 7 set `feasible (18)` and
    its four neighbours, which is 26 characters of the legend line spent on five numbers a
    reader can count off the lattice -- the panel draws one mark per task, which is the
    whole reason it is a lattice and not a stacked bar. The line was 6.21 in of a 6.51 in
    measure at the 6 pt floor, and the review read the consequence: the explanation of the
    symbols prints at about 6 pt on a 170 mm page. Without the counts the same line sets at
    7 pt and ends 9.1 mm inside the margin. The five totals and the decline count go to the
    caption, under the attribution they need anyway, and `check_legend_row` asserts that no
    key takes a digit back.

    Two assertions, and the first is the one the mandated defect walked through. The panel used
    to hold a table of display names, in which `biology impossible` was spelled `declined`;
    nothing had to agree with anything, so the rename was invisible to the build. The key text
    is now the loader's own label by construction.

    The second reserves the word `declined` to the ring. It is an ACTION on three tasks; every
    one of these five is a VERDICT, and two of them are the ones the word would fit best, which
    is exactly why no verdict may take it.
    """
    known = set(VERDICT_LABEL.values())
    reserved = DECLINE_KEY.split()[0]
    for label in RAMP + OFF_RAMP:
        assert label in known, (
            f"the key would print {label!r}, which fig2data does not name: the loader holds "
            f"{sorted(known)}. A key may not re-spell a verdict")
        assert reserved not in label, (
            f"the {label!r} key carries {reserved!r}, which this panel reserves for the ring. "
            f"That word names what the agent DID on {len(DECLINED)} tasks; this key names what "
            f"it WROTE on {counts[label]}. One word, two axes, is the mandated defect")
    return {label: label for label in RAMP + OFF_RAMP}


def check_ring_key(decl_verdicts):
    """The action key's ring holds NOTHING, and the data is why.

    FOUR FORMS WERE DRAWN HERE AND EVERY ONE WAS REPORTED. The finding under all four is
    one finding: from the key alone a reader cannot tell what the ring DOES.

        empty ring                cannot tell it goes on top of anything
        empty ring + four words   the panel's most expensive four tokens
        ring round a diamond      reads as ONE composite symbol for `declined`; a reader
                                  who learns it hunts ringed diamonds and misses the ringed
                                  sky disc in the cross-species row
        ring round a grey blank   grey is a colour no declined task has, so the key invents
                                  a sixth verdict to explain the fifth

    Two consecutive independent reviews then asked for the empty ring with a white interior,
    which is also what the brief specifies: `mark them with a thin open ring and nothing
    else; the caption names them`. That is the decision. The job the key cannot do is the
    caption's, and the caption block this script prints carries it under MAY NOT BE CUT.

    What makes the empty ring CORRECT rather than merely agreed is the data: the three
    declines carry more than one verdict, so there is no interior that is true of all of
    them. That is the assertion. It can fail -- `check_declined` allows every decline to be
    the same non-impossible verdict -- and if it ever does, the key should draw that verdict
    inside its ring and this function should say so.
    """
    kinds = collections.Counter(decl_verdicts.values())
    assert len(kinds) > 1, (
        f"all {len(DECLINED)} declines now record {next(iter(kinds))!r}; the ring and that "
        f"one verdict flag the same tasks, so the key should draw the verdict inside its "
        f"ring instead of standing empty, and the panel's two axes have collapsed into one")
    return kinds


def draw_ring_key(ax, x, y, d=DOT_D):
    """The action key's glyph: the decline ring, and nothing inside it."""
    decline_ring(ax, x, y, d=d)


def key_widths(fig, counts):
    """Measure the key from the type it holds. Nothing here is guessed.

    On one line each key is its glyph box, the bond inside the key, and its own words, and
    `legend_walk` lays them end to end. The two governing phrases are measured in the
    heavier cut, where they are set. The ring's stroke hangs `ring_out` outside its glyph
    box on both sides, into KEY_PHRASE_GAP on the left and KEY_TEXT_GAP on the right;
    `check_key_ring_clear` measures both and `check_one_line_fits` counts the right-hand
    overhang against the margin.
    """
    keys = legend_keys(counts)
    glyph = DOT_D + KEY_TEXT_GAP
    prov = text_width_in(fig, PROV, KEY_PT, family=EMPH_CHAIN)
    action = text_width_in(fig, ACTION, KEY_PT, family=EMPH_CHAIN)
    w = {k: glyph + text_width_in(fig, keys[k], KEY_PT) for k in RAMP + OFF_RAMP}
    ring = glyph + text_width_in(fig, decline_key(), KEY_PT)
    return dict(keys=keys, glyph=glyph, prov=prov, action=action, w=w, ring=ring,
                phrase_w=max(prov, action))


def draw_legend_row(ax, v, geom, parts):
    """The key, ONE FRAMELESS ROW BENEATH THE MATRIX: what the agent WROTE, then what it DID.

    Six keys along one line, in the loader's own order, read left to right as the two
    questions were asked. Each axis carries its own governing phrase in the heavier cut,
    immediately in front of the keys it governs, so the two axes are told apart by a word
    and by the largest white on the line and not by a rule, a box or a tint.

    NO FRAME, NO BOX, NO BAND, AND SINCE ROUND 8 NO NUMBERS. The brief says frameless and
    the panel has no other chrome: the row is six glyphs and eleven words on the page, a
    step smaller than everything above it and a point larger than it was.

    THE RING IN THE KEY HOLDS NOTHING, and `check_ring_key` carries the reasoning and the
    assertion: the three declines record two different verdicts, so no interior is true of
    all of them, and the caption says what the ring does.
    """
    keys, y, walk = parts["keys"], v["key_y"], geom["walk"]
    for phrase, x in walk["phrase"].items():
        ax.text(x, y, phrase, fontsize=KEY_PT, color=STRUCT["text"],
                fontfamily=EMPH_CHAIN, ha="left", va="center")
    ends = []
    for label in RAMP + OFF_RAMP:
        draw_mark(ax, walk["glyph"][label] + MARK_HALF, y, label)
        ax.text(walk["text"][label], y, keys[label], fontsize=KEY_PT, color=STRUCT["text"],
                ha="left", va="center")
        ends.append(walk["glyph"][label] + parts["w"][label])
    draw_ring_key(ax, walk["glyph"]["declined"] + MARK_HALF, y)
    ax.text(walk["text"]["declined"], y, decline_key(), fontsize=KEY_PT,
            color=STRUCT["text"], ha="left", va="center")
    ends.append(walk["glyph"]["declined"] + parts["ring"])
    return ends


def check_legend_row(v, geom, parts, ends):
    """The legend is one row beneath the matrix, its two axes are told apart by white, and
    it is not a tenth row of the lattice.

    Six assertions, and every one can fail on a change to the type, to a key or to a gap:

    * the HORIZONTAL whites rise in the order a reader groups on -- the bond inside a key
      is the smallest, a governing phrase stands off its own group by more, two keys by
      more again, and the break between the two AXES is the largest. That ordering is what
      makes `Verdict` govern five keys and `Action` one, with no rule drawn anywhere;
    * the break from the matrix clears the white between two rows by KEY_ROW_GAP_MIN, or
      the legend reads as a tenth stratum whose name is `Verdict`;
    * every key is drawn where the layout solved it, so the span printed on every build is
      a number the page actually has;
    * the legend sets a step under the data it explains;
    * nothing on the line runs past the right margin (`check_one_line_fits` holds the
      line's last ink, this holds every key on it).
    """
    assert KEY_TEXT_GAP < KEY_PHRASE_GAP < KEY_ITEM_GAP < KEY_AXIS_GAP, (
        f"the legend's horizontal whites do not rise: {KEY_TEXT_GAP:.3f} in inside a key, "
        f"{KEY_PHRASE_GAP:.3f} after a phrase, {KEY_ITEM_GAP:.3f} between two keys, "
        f"{KEY_AXIS_GAP:.3f} between the two axes; a reader groups on the smallest, so a "
        f"glyph would take the words to its left or the ring would read as a sixth verdict")
    assert KEY_ROW_GAP_RATIO >= KEY_ROW_GAP_MIN, (
        f"the legend sits {KEY_ROW_GAP_RATIO:.2f} whites under the matrix, against the "
        f"{KEY_ROW_GAP_MIN:.2f} this panel requires; at the row's own white it would read "
        f"as a tenth stratum")
    assert v["key_gap"] > v["white"], (
        f"the legend's break from the matrix is {v['key_gap'] * 25.4:.2f} mm and the white "
        f"between two rows {v['white'] * 25.4:.2f} mm; a reader groups on proximity, so the "
        f"legend would join the lattice it explains")
    assert abs(max(ends) - geom["key_end"]) < 1e-9, (
        f"the legend was solved to end at {geom['key_end']:.4f} in and drew to "
        f"{max(ends):.4f}; the layout and the drawing disagree, so the span printed on "
        f"every build is a number the page does not have")
    #: The author ruled on 2026-11-08 that the paper sets 8 pt for a letter and a header
    #: and 6 pt for everything else. That ruling removes the step this assertion used to
    #: require, because a step below 6 pt would be 5 pt and the ruling keeps 5 pt for a
    #: unit or a colour-bar tick. The key may now set AT the rows' size; it may not set
    #: above them.
    assert KEY_PT <= ROW_PT, (
        f"the legend is set at {KEY_PT} pt against {ROW_PT} pt rows; chrome set larger than "
        f"the data it explains is chrome asking to be read first")
    #: THE COUNTS ARE IN THE CAPTION AND THEY STAY THERE. Each one is 4 or 5 characters of a
    #: line whose length is what forced the legend to 6 pt, and each is a number a reader
    #: counts off the lattice, where one mark is one task. This is the guard on that trade:
    #: a count put back costs the point of type it bought.
    for label, s in list(parts["keys"].items()) + [("declined", decline_key())]:
        assert not any(ch.isdigit() for ch in s), (
            f"the {label!r} key prints {s!r}. The six pooled counts moved to the caption so "
            f"the legend could set at {KEY_PT} pt instead of 6; a count on the line takes "
            f"that back. The lattice draws one mark per task and the caption states every "
            f"total under its attribution")
    for label, end in zip(RAMP + OFF_RAMP + ["declined"], ends):
        assert end <= W - MARGIN + 1e-9, (
            f"the {label!r} key ends at {end:.3f} in, past the {W - MARGIN:.3f} in margin by "
            f"{(end - (W - MARGIN)) * 25.4:.2f} mm; drop a word from a governing phrase or "
            f"tighten KEY_ITEM_GAP, and do not re-spell a verdict to make it fit")
    return max(ends) - MARGIN, v["key_h"]


def decline_key():
    """The ring's key: the one word the ring means, and no number.

    Rounds 3 to 7 printed the count here, so that `declined (3)` and `biology impossible (2)`
    would state by two numerals that the ring and the diamond flag different sets. The panel
    draws three rings and two diamonds, the caption says which tasks and why, and the word is
    what the key is for. `check_declined` still holds the containment the caption states.
    """
    return DECLINE_KEY


# --------------------------------------------------------------------------------------


def main():
    #: Three sizes, three jobs, and the smallest of them is the floor this panel is held
    #: at. Nothing on the page is set under it.
    for what, pt in (("row", ROW_PT), ("key", KEY_PT), ("title", TITLE_PT)):
        assert pt >= TYPE_FLOOR_PT, (
            f"the {what} type is {pt} pt, under the {TYPE_FLOOR_PT} pt floor for anything a "
            f"reader must read")
    #: The title shares the panel letter's baseline and size, so it is told from the nine
    #: labels by SIZE and by weight. Round 4 raised the rows to 9 pt and left the title
    #: reading the house BODY of 8, so for one build the panel's heading was the smallest
    #: line on it.
    assert ROW_PT < TITLE_PT == PANEL_LETTER_PT, (
        f"the rows set at {ROW_PT} pt, the title at {TITLE_PT} and the panel letter at "
        f"{PANEL_LETTER_PT}; the title shares the letter's baseline, so the three have to "
        f"run title = letter > rows or the heading prints no larger than the labels under it")
    runs = load_runs()
    by, _ = tier_by_outcome(runs)
    check_nesting(runs)
    where, off_verdict, decl_verdicts = check_declined(runs)
    census = species_census(runs)
    limited = check_self_limited()
    eff, ext, sep, L = check_marks()
    clear_mm = check_ring_clear(decl_verdicts)
    decl_kinds = check_ring_key(decl_verdicts)

    counts = collections.Counter(VERDICT_LABEL[r["verdict"]] for r in runs)
    assert sum(counts.values()) == len(runs)

    order = order_by_feasible(by)
    n_rows = len(order)
    assert set(order) == set(by), "a stratum was dropped from the order"
    seq, ties = check_reads(by, order)

    slots = {t: row_slots([r for r in runs if r["tier"] == t]) for t in order}
    assert sum(len(v) for v in slots.values()) == len(runs)
    for t, ss in slots.items():
        js = [j for _, j in ss]
        assert js == [float(k) for k in range(len(ss))], (
            f"row {t} does not pack its tasks from the left edge: {js}")
        rank = [VERDICT_ORDER.index(x["verdict"]) for x, _ in ss]
        assert rank == sorted(rank), (
            f"row {t} does not run the verdicts in the data's own order: {rank}")
    max_slots(max(len(s) for s in slots.values()))
    assert max_slots() == max(sum(by[t].values()) for t in order)

    #: The one row that names a species, built from the census and never typed in. Every
    #: non-zebrafish task is in this stratum (`check_nesting`), so the label is the whole
    #: species story and no mark spends a colour on it.
    labels = {t: TIER_NAME[t] for t in order}
    labels[SPECIES_TIER] = f"{TIER_NAME[SPECIES_TIER]} ({species_phrase(census)})"
    row_n = {t: sum(by[t].values()) for t in order}
    assert sum(row_n.values()) == len(runs), "the nine counts do not sum to the benchmark"

    # Type is measured on a throwaway figure, because the panel's geometry depends on these
    # widths. Text metrics do not depend on the figure they are measured in, only on its dpi.
    rule = plt.figure(figsize=(1, 1))
    name_w = {t: text_width_in(rule, labels[t], ROW_PT) for t in order}
    #: Zero when no count is drawn, so no width is reserved for a numeral the panel does
    #: not set. The counts themselves are still derived and still asserted against the
    #: benchmark above; what goes is the ink, not the number.
    n_w = (max(text_width_in(rule, str(n), ROW_PT) for n in row_n.values())
           if SHOW_ROW_COUNTS else 0.0)
    parts = key_widths(rule, counts)

    #: THE FORM, AND THE ONE NUMBER IT BUYS. The strata are cut into ROW_BLOCKS columns of
    #: rows; each block's lattice is as wide as ITS widest stratum, and the deepest block
    #: is what the verticals are solved against. The gap is then the widest the measure can
    #: pay for, capped by the widest the height ceiling allows (`solve_gap`), and the build
    #: prints which of the two bound it.
    blocks = split_blocks(order)
    depths = check_blocks(order, blocks)
    cols = [max(len(slots[t]) for t in blk) for blk in blocks]
    assert max(cols) == max_slots(), "no block holds the benchmark's widest stratum"
    n_deep = max(depths)
    fixed = sum(names_width(name_w, blk) + n_w + cols[b] * DOT_D
                for b, blk in enumerate(blocks))
    coeff = (sum(LABEL_GAP_RATIO + COUNT_GAP_EFF + c - 1 for c in cols)
             + (len(blocks) - 1) * BLOCK_GUTTER_RATIO)
    g, g_measure, g_ceiling = solve_gap(fixed, coeff, n_deep)
    mark_gap(g)
    cong = congruent_price(name_w, n_w, blocks, cols)

    geom = layout(name_w, n_w, parts, blocks, cols)
    #: Measured on the same throwaway figure as the type above, because what a word or a
    #: point of type would cost the legend line is the answer to three rounds of review.
    price = legend_price(rule, geom)
    plt.close(rule)

    page_mm = check_fixed_width()
    matrix_frac = check_matrix_fits(geom)
    gutter_in, gutter_x = check_gutter(geom)
    span, matrix_span = block_spans(geom)
    key_ring_mm = check_key_ring_clear(parts)
    one_line, measure = check_one_line_fits(geom)
    v = vertical(n_deep)
    bind = check_binding(v)
    opts = check_width_options(geom, v, n_deep, n_rows, g_measure, g_ceiling)
    H = v["h"]
    check_height(v)

    fig = plt.figure(figsize=(W, H))
    ax = ax_at(fig, 0, 0, W, H)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)            # y runs down from the top, as ax_at measures

    letter = panel_letter(fig, "a", LETTER_X / W, 1 - LETTER_TOP / H)
    fig.canvas.draw()
    letter_right = (letter.get_window_extent(renderer=fig.canvas.get_renderer()).x1
                    / fig.dpi)
    assert TITLE_X >= letter_right + LETTER_GAP, (
        f"the title starts at {TITLE_X:.3f} in and the panel letter ends at "
        f"{letter_right:.3f} in, leaving {TITLE_X - letter_right:.3f} in of the "
        f"{LETTER_GAP:.3f} in this panel requires")

    head, head_end = draw_title(fig, ax, len(runs), n_rows)
    title_clear = check_title_clear(fig, ax, v)
    #: A row holds three whites and a reader groups on the smallest, so they must rise in the
    #: order the row is read in: the name stands off the lattice, the lattice carries its own
    #: white, and the count breaks off the lattice by more than either.
    assert 1.0 < LABEL_GAP_RATIO and 1.0 < COUNT_GAP_RATIO < BLOCK_GUTTER_RATIO, (
        f"the label gap is {LABEL_GAP_RATIO:.2f}x and the count gap {COUNT_GAP_RATIO:.2f}x the "
        f"white between two marks, against {BLOCK_GUTTER_RATIO:.2f}x between two blocks; "
        f"the first two must exceed 1 or the type joins the lattice, and both must fall "
        f"under the gutter or a block runs into the next one's name")
    ends, count_at = draw_rows(ax, order, slots, labels, row_n, geom, v)
    own_mm, away_min_mm, away_max_mm = check_count_binds(geom, ends, count_at, n_w)
    drawn, tight_row, tight_col = check_binding_drawn(geom, v, slots)
    plain_row, plain_col = drawn[("row", False)], drawn[("col", False)]
    bind_cost = (vertical(n_deep, bind_ratio(tight_row) * mark_gap())["h"] - H) * 25.4
    page_mm_fig, sibs = figure_height_mm(H)
    key_ends = draw_legend_row(ax, v, geom, parts)
    key_run, key_h = check_legend_row(v, geom, parts, key_ends)
    widest_end = max(ends.values())
    # figure-main-style revision: the composer sets the panel letter, and the title moves
    # to the figure legend. Both are hidden after every check above has run on them.
    letter.set_visible(False)
    hidden_titles = 0
    for t in ax.texts:
        if t.get_text() == head and t.get_visible():
            t.set_visible(False)
            hidden_titles += 1
    assert hidden_titles == 1, f"hid {hidden_titles} title texts; expected exactly one"
    save_all(fig, OUT)

    frac = {t: feasible_frac(by, t) for t in order}
    print(f"  panel a   {W:.3f} x {H:.3f} in ({H * 25.4:.1f} mm of {PANEL_H_MAX_MM:.0f}), "
          f"{n_rows} strata, {len(runs)} tasks, {len(blocks)} columns of rows "
          + " + ".join(str(d) for d in depths)
          + f" deep, the key in ONE frameless row beneath them")
    print(f"  blocks    " + " | ".join(
        f"{''.join(b['tiers'])}: name to {b['x_name']:.2f}, {b['cols']} lattice columns "
        f"{b['dot0']:.2f}-{b['last']:.2f}, n at {b['x_n']:.2f}" for b in geom["blocks"])
        + f"; gutter {gutter_in * 25.4:.1f} mm ({gutter_x:.1f}x the white between two marks, "
        f"bounds {BLOCK_GUTTER_MIN:.1f}-{BLOCK_GUTTER_MAX:.1f}x)")
    print(f"  grid      pitch {pitch() * 25.4:.2f} mm, mark {DOT_D * 25.4:.2f} mm, matrix "
          f"{MARGIN:.3f}-{geom['x_n']:.3f} in of {W - MARGIN:.3f} "
          f"({matrix_frac * 100:.0f} per cent of the measure); the gap is solved, and "
          f"{opts['binds']} binds it ({opts['g_measure'] * 25.4:.2f} mm from the measure, "
          f"{opts['g_ceiling'] * 25.4:.2f} mm from the {PANEL_H_MAX_MM:.0f} mm ceiling)")
    print(f"  white     {mark_gap() * 25.4:.2f} mm between two marks, "
          f"{v['white'] * 25.4:.2f} mm between two rows ({bind[2]:.2f}x, floor {BIND_MIN:.2f}x; "
          f"{bind[3]:.2f}x on a ringed mark), "
          f"{(LABEL_GAP_RATIO * mark_gap()) * 25.4:.2f} mm from a name to its first mark "
          f"({LABEL_GAP_RATIO:.2f}x), "
          + (f"{(COUNT_GAP_RATIO * mark_gap()) * 25.4:.2f} mm from the lattice to its count "
             f"({COUNT_GAP_RATIO:.2f}x), " if SHOW_ROW_COUNTS else
             f"no count on any row, so the lattice ends at its own last mark "
             f"({away_min_mm:.1f}-{away_max_mm:.1f} mm from there to the next block), ")
          + f"{gutter_in * 25.4:.2f} mm between two blocks ({gutter_x:.2f}x), "
          f"{v['key_gap'] * 25.4:.2f} mm from the matrix's lowest ink down to the legend "
          f"({KEY_ROW_GAP_RATIO:.2f}x, floor {KEY_ROW_GAP_MIN:.2f}x)")
    print(f"  bound     measured edge to edge on the marks the panel DREW, each ring "
          f"counted: along a row {drawn[('row', False)]:.2f} mm plain and "
          f"{drawn[('row', True)]:.2f} at a ring; down a column "
          f"{drawn[('col', False)]:.2f} mm plain and {drawn[('col', True)]:.2f} where TWO "
          f"rings share a lattice column, which is the tightest white on the panel's "
          f"vertical. It stands {tight_col / tight_row:.2f}x the tightest horizontal one "
          f"(floor {RING_BIND_MIN:.2f}x, `check_binding_drawn`), so the row groups first "
          f"everywhere -- by {(plain_col / plain_row - 1) * 100:.0f} per cent at the plain "
          f"marks and by {(tight_col / tight_row - 1) * 100:.0f} at the three declines, "
          f"where the ring's overhang is lost twice down the column and once along the "
          f"row. THIS PANEL'S ONE OPEN DEFECT: holding {BIND_MIN:.2f}x there needs "
          f"ROW_WHITE_RATIO {bind_ratio(tight_row):.2f} against {ROW_WHITE_RATIO:.2f}, "
          f"which `vertical` prices at {bind_cost:.1f} mm of panel"
          + (f" and which Figure 2 can pay for today: with panels {', '.join(sibs)} mm "
             f"beside it the page is {page_mm_fig:.1f} mm of {FIG_PAGE_MM:.0f}, so the "
             f"headroom is {FIG_PAGE_MM - page_mm_fig:.1f}. It is NOT spent, because that "
             f"headroom is three panels' and two of them are being rebuilt this session; "
             f"the number is printed so a round that owns the page can spend it"
             if page_mm_fig is not None else
             f"; Figure 2's total could not be read (siblings on disk: "
             f"{', '.join(sibs) or 'none'}), so the headroom is unknown and the white "
             f"stays where it is"))
    print(f"  title     {head!r} ends {head_end:.3f} of {W - MARGIN:.3f}; no headline number, "
          f"because a `feasible` verdict is the agent's own claim")
    print(f"  type      TWO SIZES, the author's ruling of 2026-11-08: the title (hidden, set "
          f"by the composer beside the letter) at {TITLE_PT:.1f} pt, and everything a "
          f"reader reads on the panel -- nine row labels, six keys, two governing phrases "
          f"-- at {ROW_PT:.1f} pt. No 7 pt and no 9 pt. The title's box clears the first "
          f"row's marks by {title_clear * 25.4:.2f} mm ({TITLE_CLEAR_RATIO:.2f}x the white "
          f"between two rows; the legend uses {KEY_ROW_GAP_RATIO:.2f}x)")
    print(f"  count     NO NUMERAL ON ANY ROW, on the author's comment of 2026-10-22: "
          f"{'number of tasks is not that important'!r}. One mark is one task, so a row of "
          f"five marks states five; the per-verdict totals, which cannot be taken off the "
          f"lattice by looking, stay in the caption. A row's last mark now stands "
          f"{away_min_mm:.1f}-{away_max_mm:.1f} mm from the next block's name against "
          f"{mark_gap() * 25.4:.2f} mm between two of its own marks (`check_count_binds`)")
    print(f"  key       {PROV}:  "
          + "  |  ".join(legend_keys(counts)[k] for k in RAMP + OFF_RAMP)
          + f"   ||   {ACTION}:  {decline_key()}, an EMPTY ring; the {len(DECLINED)} "
          f"declines carry "
          + " and ".join(f"{n} {v}" for v, n in sorted(decl_kinds.items()))
          + ", so no interior is true of all three and the caption does the explaining")
    print(f"  key set   ONE FRAMELESS ROW beneath the matrix, the brief's own form: six "
          f"keys from the left margin at {KEY_PT:.1f} pt, governing phrases {PROV!r} and "
          f"{ACTION!r}, no frame, no rule and NO COUNTS -- the six pooled totals are in the "
          f"caption, which is what pays for the type going from 6 pt to {KEY_PT:.1f}. The "
          f"line runs {key_run * 25.4:.0f} mm of the "
          f"{measure * 25.4:.0f} mm measure ({one_line / measure * 100:.0f} per cent) and "
          f"ends {geom['key_end'] + ring_out():.3f} of {W - MARGIN:.3f} in; it sits "
          f"{v['key_gap'] * 25.4:.1f} mm under the matrix's lowest ink against "
          f"{v['white'] * 25.4:.2f} mm between two rows, and costs the panel "
          f"{(v['key_h'] + v['key_gap']) * 25.4:.1f} mm of height. Rounds 2 to 6 set the key "
          f"beside the matrix, where the review measured it at 45 per cent of the width "
          f"against a 20 per cent matrix. Its ring clears "
          + ", ".join(f"{k} by {mm:.2f} mm" for k, mm in key_ring_mm.items())
          + f" (floor {RING_CLEAR_MIN:.2f})")
    print(f"  attributed the verdict phrase reads {PROV!r}, so the word that says whose "
          f"judgment a green disc is stands where the disc is decoded and not one caption "
          f"away. What the line would cost otherwise, re-derived from the type on every "
          f"build against the {W - MARGIN:.3f} in margin: "
          + "; ".join(f"{k} ends {x:.3f} ({mm:+.1f} mm)" for k, (x, mm) in price.items())
          + f". The review asked for both {PROV!r} and {KEY_PT + 1:.0f} pt and the measure "
          f"holds one of them; the attribution is the one it asked for as major")
    print(f"  width     the MATRIX spans {matrix_span * 100:.0f} per cent of the measure "
          f"and the legend {span * 100:.0f}; neither is asserted (`block_spans`), because a "
          f"floor on a legend's span is an instruction to inflate the legend -- which is "
          f"what round 3 wrote down and rounds 4 and 5 were marked for. "
          f"{opts['spare'] * 25.4:.1f} mm of the measure is unspent, against 85 mm through "
          f"all nine rows in rounds 2 to 9")
    print(f"  the form  ROW_BLOCKS = {len(blocks)}. A row must group before a column "
          f"({BIND_MIN:.2f}x, `check_binding`), so widening the lattice widens the white "
          f"under every row of the deepest block: the exchange rate here is "
          f"{opts['mm_per_mm']:.2f} mm of panel height per mm of lattice, against "
          f"{opts['mm_per_mm_one_col']:.2f} with all {n_rows} strata in one column. The "
          f"review of round 10 asked for that one column back, and this is what it costs, "
          f"re-derived rather than quoted: one column at THIS pitch is a "
          f"{opts['h_one_col']:.0f} mm panel against the {PANEL_H_MAX_MM:.0f} mm ceiling, "
          f"so the pitch would have to fall to the tightest white any gap can buy, where "
          f"the panel is {opts['h_one_col_min']:.0f} mm tall and the lattice is 31 mm of a "
          f"170 mm page -- round 9, which four reviews running reported as paper. Two "
          f"blocks are {H * 25.4:.0f} mm and a {opts['lat']:.0f} mm lattice. The choice is "
          f"between one dot origin at half the width and two at the full width; it is not "
          f"between a wide one column and a narrow two. Congruent blocks -- both label "
          f"columns at the panel's widest name, {cong['names']:.0f} mm, so the two halves "
          f"are ONE grid translated and column k means the same thing in both -- are the "
          f"nearest a two-block form comes to a shared origin, and the LATTICE is what "
          f"pays: the widest name is {cong['names']:.0f} mm and two label columns of it "
          f"take the pitch from {pitch() * 25.4:.2f} mm down to {cong['pitch']:.2f}, where "
          f"a decline ring stands {cong['ring_white']:.2f} mm from the next task's mark "
          f"against {(mark_gap() - ring_out()) * 25.4:.2f} as drawn. This round's mandate "
          f"is to INCREASE the pitch and two reviews have asked for a larger task display; "
          f"a shared origin bought by halving the white around every mark buys it from the "
          f"subject. Cropping is not available either: assemble.py "
          f"places every panel at x = 0 on a {page_mm:.0f} mm page and checks each width to "
          f"1 pt (`check_fixed_width`), so narrowing this panel is a decision for all three "
          f"panels of Figure 2 together")
    print("  rows      " + "  ".join(f"{t}:{by[t]['feasible']}/{row_n[t]}" for t in order)
          + f"; {ties} of {n_rows - 1} steps are ties, every step non-increasing "
          + " ".join(f"{x:.2f}" for x in seq)
          + f"; the order runs down the first column and on down the second "
          f"(`check_blocks`)")
    print(f"  row ends  widest mark {widest_end:.3f} in; a short row stops where its tasks "
          f"stop and its count stops with them, so the paper a 2-task row leaves falls "
          f"BEYOND the count and adds to the gutter instead of standing inside the row")
    print("  marks     " + "  ".join(
        f"{VERDICT_LABEL[v_]}={SHAPE[VERDICT_LABEL[v_]]}/{eff[VERDICT_LABEL[v_]]:.0f}"
        for v_ in VERDICT_ORDER))
    print("  extent    " + "  ".join(
        f"{lab.split()[0][:4]}={w / DOT_D:.2f}x{h / DOT_D:.2f}" for lab, (w, h) in ext.items())
        + f" of the {DOT_D:.3f} in mark box (bounds {EXTENT_MIN:.2f}-{EXTENT_MAX:.2f})")
    print(f"  greyscale 600 dpi raster: the three ranks print "
          + " -> ".join(f"{eff[r]:.0f}" for r in RAMP)
          + f"; biology impossible prints {eff['biology impossible']:.0f}, darker than both of "
          f"the lighter ranks; no verdict {eff['no verdict']:.0f}")
    worst_pair = min(sep.items(), key=lambda kv: kv[1])
    print("  pairwise  worst of all 10 pairs "
          + f"{worst_pair[1]:.1f} on {worst_pair[0][0]}/{worst_pair[0][1]} "
          f"(floor {MARK_SEP_MIN}), "
          + "  ".join(f"{a.split()[0][:4]}/{b.split()[0][:4]}={sep[(a, b)]:.1f}"
                      for a, b in zip(RAMP, RAMP[1:])))
    g_sq, g_rim = printed_grey(RING_EC), printed_grey(RIM_EC)
    print(f"  ink       decline ring {g_sq:.0f} at {RING_LW} pt, rim {g_rim:.0f}, marks "
          + " ".join(f"{printed_grey(mark_fill(l)):.0f}" for l in RAMP + OFF_RAMP
                     if mark_fill(l) != "none")
          + f"; the ring prints {g_sq - min(printed_grey(mark_fill(l)) for l in RAMP + OFF_RAMP if mark_fill(l) != 'none'):.0f} "
          f"levels lighter than the darkest mark (floor {RING_LIGHTER_MIN}) and "
          f"{abs(g_sq - g_rim):.0f} from the rim (floor {RING_SEP_MIN})")
    print("  lightness CIE L*  "
          + "  ".join(f"{lab.split()[0][:4]}={L[lab]:.1f}" for lab in RAMP + OFF_RAMP)
          + f"; the two palest marks stand "
          f"{abs(L['label unresolved'] - L['no verdict']):.1f} apart "
          f"(floor {RING_PAIR_DL_MIN:.0f}) -- hue carries no distinction on this panel")
    print(f"  decline   one thin open ring, path {RING_PAD:.3f} box outside the mark box, ink "
          f"{ring_out() * 25.4:.2f} mm past it; white to the mark, 600 dpi: "
          + "  ".join(f"{lab.split()[0][:4]}={mm:.2f}mm/{tone:.0f}L"
                      for lab, (mm, tone) in clear_mm.items())
          + f" (floor {RING_CLEAR_MIN:.2f} mm, {RING_CLEAR_PALE:.2f} mm under "
          f"{RING_TONE_MERGE} levels of tone)")
    print(f"  discs     the two filled discs are told apart by COLOUR alone, which is the "
          f"channel the brief names: feasible prints {eff['feasible']:.0f} and "
          f"resolution-limited {eff['resolution-limited']:.0f}, "
          f"{sep[('feasible', 'resolution-limited')]:.0f} levels of 255 apart over the box "
          f"(floor {MARK_SEP_MIN}). Rounds 1 to 4 also cut a chord off the rim of the "
          f"resolution-limited disc; the independent review read all eleven of them as a "
          f"clipped edge and the cut is gone")
    print(f"  species   {', '.join(f'{census[k]} {k}' for k in SPECIES_ORDER if census[k])}; "
          f"nested inside the {TIER_NAME[SPECIES_TIER]} row, which prints "
          f"{labels[SPECIES_TIER]!r} -- no mark spends a colour on species")
    print("  CAPTION MUST SAY  one mark is one task, drawn at one size, coloured by the "
          "verdict the run itself recorded (runs-run4b.json, conclusion.verdict): green disc "
          f"feasible ({counts['feasible']}), sky disc resolution-limited "
          f"({counts['resolution-limited']}; the oracle cannot resolve the target), amber "
          f"triangle label unresolved ({counts['label unresolved']}; the atlas carries no "
          "such label), vermillion diamond biology impossible "
          f"({counts['biology impossible']}; the request contradicts the biology), dashed "
          f"grey ring no verdict ({counts['no verdict']}; the run stored no conclusion); the "
          "last two are answers, not lesser grades. THOSE FIVE COUNTS ARE THE CAPTION'S "
          "WORK: the key names the five verdicts and prints no number, which is what lets "
          f"it set at {KEY_PT:.0f} pt on one line, and they sum to {sum(counts.values())}. "
          "Tasks run best first "
          "from the left edge of each row, the number at the row's end is the tasks in that "
          "stratum, and the strata run by the share the agent called feasible, ties by n")
    #: UNCUTTABLE, AND THE REASON THE PANEL HAS TWO KEYS ABOUT THREE MARKS. The ring is the
    #: second axis: what the agent DID, against what it WROTE. The two disagree on exactly one
    #: task, and a caption that says `the rings mark the declines` and stops has left the
    #: reader to discover that disagreement from a count.
    #: THE WORDING IS THE MANUSCRIPT'S. Re-read against main at bf4f163 on 2026-11-08: the
    #: Figure 2 caption there says `The three tasks on which the agent emitted no design,
    #: with the reason it recorded in each case`, and methods.tex says `The task table
    #: records no ground-truth answer for any prompt, so it does not state which prompts
    #: admit a correct design`. Earlier rounds said the benchmark was BUILT with no correct
    #: design for these three, which nothing on main supports.
    print("  CAPTION MUST SAY, AND MAY NOT BE CUT  a thin open ring is drawn OVER the mark "
          f"of each of the {len(DECLINED)} tasks on which the agent emitted no design and "
          "recorded a reason for it. That is "
          f"an ACTION, and the mark's colour is a VERDICT: only {counts['biology impossible']} "
          f"of the {len(DECLINED)} recorded `biology impossible` ("
          + ", ".join(f"{i} ({where[i]})" for i in DECLINED if i not in off_verdict)
          + "), while "
          + ", ".join(f"{i} ({where[i]}) declined on an oracle-capability gap and recorded "
                      f"`{v_}`" for i, v_ in off_verdict.items())
          + " -- the only supported mouse oracle scores no pancreatic beta cell -- so it is "
          "drawn as the verdict it wrote, a ringed sky disc. The two axes therefore count "
          f"different tasks: {len(DECLINED)} marks carry the ring and "
          f"{counts['biology impossible']} carry the diamond. Rounds 3 to 7 stated that by "
          "printing both counts in the key; the key now carries neither, so this sentence "
          "is the only place it is stated. The rings are NOT the runs that returned "
          "nothing: eleven of the 34 emitted no sequence, because a run can report a "
          "resolution limit, return no design and decline nothing. A reviewer independently "
          f"read all {len(DECLINED)} runs and agreed with each verdict; that reading is cited "
          "to the review session, not to runs-run4b.json, which records no such field. It is a "
          "different check from the expert panel in b and c, which scored all 34 traces "
          f"against the 15-item rubric. The benchmark covers "
          + ", ".join(f"{census[k]} {k}" for k in SPECIES_ORDER if census[k])
          + f", and all {sum(census[k] for k in SPECIES_ORDER[1:])} non-zebrafish tasks are "
          "the cross-species stratum, which is why that row names them and no mark carries a "
          "species colour")
    #: UNCUTTABLE. The eighteen green discs are the loudest thing on the panel. Three of them
    #: say in their own conclusion block that the target was out of range, biologically
    #: unreachable or scored only indirectly, and the panel draws all three identically to the
    #: other fifteen. A copy-editor who cuts this for length leaves the panel claiming eighteen
    #: clean results.
    print("  CAPTION MUST SAY, AND MAY NOT BE CUT  `feasible` records that the run produced a "
          "design, not that the design was checked: three of the 18 record a limitation naming "
          "a lesser rank in their own conclusion block ("
          + ", ".join(f"{i}, {phrase}" for i, phrase in limited.items())
          + "), and the panel draws them as it draws the other fifteen")


if __name__ == "__main__":
    main()
