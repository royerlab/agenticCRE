"""Figure 2, panel b -- agreement against pass rate, one point per rubric item.

THE FORM CHANGED ON 2026-10-24. Rounds 1-22 drew a fifteen-row table with two value
columns, two interval columns, a condition column and a count column: ninety cells and
about 300 words, which an independent review called "a miniature results section rather
than a figure that resolves in one look". The table itself is not lost; `panel_fig2c.py`
draws it and the SI prints it. The archived builder is
`archive/panel_fig2b_table_round22.py`.

What is drawn now
-----------------
Fifteen points, one per rubric item.

    x   Gwet's AC1, how well the five experts agreed
    y   judged pass rate, how often the agent passed
    two groups: six items carry a stated precondition, nine carry none

The finding is a SHAPE. The two groups pull apart along x and overlap along y, and that
dissociation is the whole claim. The exact one-sided rank-sum over all C(15,6) = 5005
splits is computed in `rank_sum` on both axes and separates the groups on one of them:

    Gwet's AC1          rank sum 26,  p = 0.0038
    judged pass rate    rank sum 35,  p = 0.0723, inconclusive

The gated pass rates are bimodal -- 0.558, 0.609, 0.639, 0.878, 0.897, 0.941 -- so three
of the six pass as well as any ungated item.

What round 1's review changed, and why
--------------------------------------
The round-1 title read "Agreement separates items with a precondition; pass rate does
not". The review called that a non-result dressed as a result: three of the six
preconditioned items DO sit below every ungated item, the group medians are 0.76 against
0.91, and p = 0.0723 licenses no claim either way. THE TITLE NOW WITHDRAWS NOTHING AND
ASSERTS NOTHING ABOUT THE PASS RATE: it reports the agreement result and marks the
pass-rate comparison inconclusive, which is what the test says. The bimodal purple spread
is left visible, because it is the evidence that the second claim cannot be made.

Four more round-1 findings are answered here:

* each p value names its test and its direction, once, beside its own axis
* both y summaries say the word "median", in the x axis's own grammar; the round-1 panel
  set two coloured numbers in the y scale column, where they read as scale labels
* the dead strip right of the plot is gone. The plot is 7% wider, the whole left margin
  is the y axis's column, and the mandated caveats are set one step ABOVE the item codes
  rather than one step below the title
* a cluster of labels no longer alternates sides. `tie_clusters` finds the points whose
  labels cannot stand at their own heights -- three items share AC1 = 0.753 exactly -- and
  fans that group to ONE side at an even pitch, with a short leader where the fan moved a
  label off its own mark

The question the review left open, answered on the panel
--------------------------------------------------------
The table's AC1 head never said which response categories enter the coefficient, so a
reader could not tell agreement-about-applicability from agreement-about-passing. Read
from `expert-reviewer-panel/harness/stats.py`, the scoring unit is

    [cell(rv, ru, it) for rv in REV if cell(rv, ru, it) not in (None, "abstain")]

so AC1 is computed over FOUR categories -- Y, N, na_item, na_agent -- with abstentions and
missing marks dropped. Agreement about whether an item applied is INSIDE the number and
cannot be separated from agreement about whether the run passed. THE X AXIS NAME SAYS SO,
where a reader meets the quantity, and `main` re-derives the four categories from the mark
distribution rather than trusting this comment.

What round 2's review changed, and why
--------------------------------------
Five findings, all about words rather than geometry.

* the group names said "6 preconditioned" and "9 without", which name no subject: a
  precondition could belong to the agent or to its inputs. They now say "6 conditional
  items" and "9 other items", and the blue name CARRIES THE INFERENCE CAVEAT -- "inferred
  from marks" -- so the qualification stands beside the points it qualifies instead of
  four lines below them in a footer
* the independence limit named two limits and no consequence. It now says what was
  scored: one system, one rubric, five proposed co-author graders, no baseline
* "applicability and spread not separated" used a word the panel never defined. The
  clause is gone from the footer and the x axis name carries "applicability included",
  which is the same fact where the reader meets the quantity
* every label in a tie cluster now carries a leader to its own marker. Round 2 read a
  column where two labels had leaders and three stood on proximity as a column a reader
  has to match one code at a time
* the SI pointer names the intervals the mandated bootstrap line describes, because no
  interval is drawn on this panel

Two round-2 suggestions were NOT taken, and the reasons are recorded so round 3 does not
re-open them:

* "remove duplicate 'inconclusive' wording from the plotting area" -- the standalone
  verdict beside the y p value is gone, but the word stays in the TITLE, which is where a
  reader who reads only one line will meet it. The design brief asks for the verdict
  beside the y p value; the title carries it instead, and `check` now holds the title to
  naming BOTH "pass-rate" and "inconclusive" so the verdict cannot drift off the quantity
  it belongs to
* "no baseline arm" lost the word "arm" to the token budget, which is the brief's and does
  not move. The clause still says a baseline was not scored

What round 3's review changed, and why
--------------------------------------
Round 3 read the bottom of the panel as ONE BLOCK: four lines carrying 54 of the panel's
119 tokens, in which "the applicability caveat and independence limit receive the same
visual treatment as bootstrap specifications". That is a layout that ranks a resample
count beside a limit on what the figure may be used to claim. The bottom is now TWO
blocks, and what separates them is weight, size and air:

    CAVEATS   three lines at CAVEAT_PT in EMPH_CHAIN -- what restricts an interpretation
    (air)     the two blocks' baselines are 2.1 intra-block pitches apart
    METHOD    two lines at READ_PT in the body face -- the mandated bootstrap recipe and
              the pointer to the SI table

Three more round-3 findings are answered:

* the groups were named "6 conditional items, inferred from marks" and "9 other items",
  and "other" names no property: the comparison group's meaning had to be inferred. Both
  names now say WHEN the items apply -- "apply only sometimes" against "always apply" --
  and `check` bans "other" from either. The inference caveat moved OFF the blue name,
  because it qualifies the GROUPING and not one group of it: applicability is read the
  same way for all fifteen items
* DEC-5's label stood 0.4 mm clear of the dashed overall-rate rule, close enough at
  170 mm for the rule to read as an underline. The rule now carries a REF_CLEAR band in
  the placer's obstacle list, `fan_cluster` SHIFTS A WHOLE TIE CLUSTER off it rather
  than moving one member out of the column, and `check` asserts the clearance on all
  fifteen labels
* the correlations had no stated consequence. CAV_APPLY now says applicability was
  inferred because nothing recorded it and that it is counted INSIDE AC1, and CAV_NA
  sits directly under it: agreement about whether an item applied cannot be told from
  agreement about whether the run passed, and the two r values are what shows it

The token budget did not move, so three strings paid for the new words: the x axis name
gave up "applicability included" to the caveat that now carries the consequence, the
independence limit dropped a "5" the bootstrap line already states, and the SI pointer
dropped "and intervals", which the bootstrap sentence it sits beside already names, and
now says "SI table" rather than naming a supplementary number nothing has fixed yet.

A fourth defect was found by reading the render at 2x rather than by the review: the x
scale row sat 0.120 in under the axis, which put the free end of each median tick inside
the ascenders of its own label, so "median 0.27" and the mark it names printed as one
glyph. The row drops X_LAB_DROP now and `main` measures the white on the drawn boxes.

What round 4's review changed, and why
--------------------------------------
Round 4 read two of the panel's own words as claims the analysis cannot make.

* THE GROUP NAMES ASSERTED AN OBSERVATION. "9 items: always apply" and "apply only
  sometimes" state what happened in the runs, while the caveat under the axis says
  applicability was never recorded. Round 3 asked for exactly those names, so the two
  rounds disagree and this build decides it against round 3: `fig2data.GATED` is a dict of
  six codes read from the RUBRIC HINTS, each with the condition the hint states, and the
  thing that is inferred from the marks is whether an item applied on a given RUN. The
  grouping is therefore a property of the rubric's text and the names now say so -- "6
  conditional items: rubric states a precondition" against "9 unconditional items" -- and
  `check` bans the applicability verbs from both, so the claim cannot come back
* "NOT-APPLICABLE MARKS DEPRESS AC1" IS A CAUSAL VERB over an observed correlation, and
  "r = -0.88 (15), -0.66 (9)" left a reader to guess what the second bracket held. The
  line is now the correlation itself, `r(AC1, not-applicable share) = -0.88 (15 items),
  -0.66 (9 unconditional)`, and `check` bans the causal verbs it used to carry

Two more round-4 findings are answered:

* the five-code column at the top right was the hardest region to follow. FAN_PITCH rises
  from 0.105 to 0.125 in, which takes the white between two deflated code boxes from
  0.2 mm to 1.0 mm, and a leader is drawn at 0.6 pt rather than 0.4 pt. The point
  assignments and the colours do not move
* "counted inside AC1" named applicability, which is not a response category. The fact it
  was reaching for belongs to the MARKS, so the x axis name carries it -- "Gwet's AC1
  (yes/no/not-applicable marks)" -- and the caveat says only what it can: applicability
  was inferred from the marks and was never recorded. The air before the method block
  drops from 5.3 mm to 4.3 mm and the panel from 112.5 mm to 110.7 mm

What stays on the panel, and in what ink
----------------------------------------
Both p values, the four group medians, the overall judged rate, the two caveats, the
bootstrap recipe verbatim and the independence limit. None of them is set below READ_PT,
which is a step ABOVE the item codes and the axis ends, and the three caveats are a
further step above that: `check` asserts that nothing a reader must read is smaller than
the panel's chrome or lighter than it, and that the caveats outrank the method block in
both size and weight. The per-item labels, conditions, counts and intervals move to the
SI, and one line of the method block says where.
"""
from __future__ import annotations

import collections
import itertools
import math
import sys

import os
#: The harness resolves its own location, so a build run from a git worktree reads
#: that worktree's assets and writes that worktree's figures. Before 2026-10-30 these
#: were absolute paths into the main checkout, so every worktree build silently wrote
#: into it and `assemble.py` could compose a panel another branch had just rebuilt.
_HERE = os.path.dirname(os.path.abspath(__file__))      # .../manuscript-figs/harness
_MFIGS = os.path.dirname(_HERE)                         # .../manuscript-figs
sys.path.insert(0, _HERE)

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from agstyle import (apply, ax_at, width_in, save_all, GREY, STRUCT, WONG,
                     EMPH_CHAIN, PANEL_LETTER_PT, GATING_INK)
from fig2data import (ITEMS, GATED, human_items, gating_split, load_stats,
                      load_rubric_short)

apply()

OUT = os.path.join(_MFIGS, "figures/panel_fig2b")

W = width_in("full")                 # 170 mm

# ---------------------------------------------------------------------------
# Type.  THREE SIZES, ORDERED BY WHAT RESTRICTS AN INTERPRETATION.
#
#   CAVEAT_PT in the heavier face: the three lines that limit what a reader may conclude
#             -- how the grouping was obtained, what AC1 counts, and who graded.
#   READ_PT   the rest of what the brief requires a reader to read: both p values, the
#             four group medians, the axis names, the bootstrap recipe, the SI pointer.
#   BODY_PT   the chrome: the fifteen item codes, the four axis end labels, the
#             reference's own value.  One step down, never under the 6 pt floor.
#
# The round-1 review read the caveats as "a small paragraph at print size" set under a
# claim at the panel's largest size, which is a layout arguing against its own caveats.
# Round 3 read them as indistinguishable from the resample counts below them. A caveat is
# now a step larger AND a weight heavier than the method block, which is the only pair of
# channels available without taking the title's size or a second colour.
#
# EMPH_CHAIN is Avenir against the body's Avenir Light: one real cut, not a synthetic
# bold. Both faces are installed here and both fall back together (Nunito Sans / Nunito
# Sans Light), so the step survives a machine without the licensed font.
#
# THE AUTHOR'S RULING OF 2026-11-08 COLLAPSES THAT LADDER TO ONE SIZE ON THE PAGE. The
# paper sets 8 pt for a panel letter and for a header and 6 pt for everything else, and no
# 7 pt or 9 pt anywhere. READ_PT and BODY_PT therefore meet at 6 pt: the step between what
# a reader must read and the chrome beside it is gone, and the only ink that keeps a size
# of its own is the letter.
#
# TITLE_PT and CAVEAT_PT size text the panel no longer prints. The title, the three
# caveats and the two method lines are drawn, checked and then hidden at the end of
# `main`, because the author ruled on 2026-11-03 that text leaves the figure for the
# legend. They are kept at their old sizes so the checks that measure them still measure
# the lines the legend now carries; no glyph at either size reaches the saved panel.
# ---------------------------------------------------------------------------

TITLE_PT = 10                        # hidden; the composer sets the header beside the letter
CAVEAT_PT = 9.5                      # hidden; the caveats are in the legend
READ_PT = 6                          # author's ruling 2026-11-08: was 8
BODY_PT = 6                          # author's ruling 2026-11-08: was 7
LETTER_PT = PANEL_LETTER_PT

# ---------------------------------------------------------------------------
# Ink.  Three registers and no fourth.
#
#   TEXT      the title, the footer, the two caveats, the axis names.  The darkest ink
#             on the panel, and everything a reader must read takes it or its group's.
#   CHROME    the axis end labels and the reference's own value.
#   the two GROUP inks, which are the only colours in the panel.
#
# fig2data's FAMILY map (BIO blue / DEC purple / VER vermillion) is NOT drawn here. One
# colour names one thing per panel, and here a colour names a group, not a family.
# ---------------------------------------------------------------------------

TEXT = STRUCT["text"]
CHROME = GREY["text"]
RULE = GREY["rule"]
# The two group colours, and why they are these, are in agstyle.GATING_INK.
GATED_INK = GATING_INK["gated"]      # the six items with a stated precondition
FREE_INK = GATING_INK["free"]        # the nine with none
REF_INK = GREY["rule"]               # the overall judged rate: a reference, not a result

#: The reference rule's dash, declared in PRINTED points. matplotlib multiplies a dash
#: tuple by the line width (`matplotlib.lines.scale_dashes`), so it is divided back out.
REF_LW = 0.7
REF_DASH = (0, tuple(d / REF_LW for d in (2.4, 1.6)))
#: The paper a label must leave between its own ink and the reference rule, in inches.
#: Round 3: DEC-5 stood 0.4 mm off the rule and "the small clearance makes the reference
#: look like an underline or an additional connector". 1.4 mm is a gap a reader sees at
#: 170 mm without the label leaving the point it belongs to. The band is an OBSTACLE in
#: the placer's own list, so the rule pushes labels the same way a label pushes a label,
#: and `check` re-measures it on all fifteen.
REF_CLEAR = 0.055

# ---------------------------------------------------------------------------
# Geometry.  Absolute inches from the top-left; the height is a sum of named bands.
# ---------------------------------------------------------------------------

X_LEFT = 0.170                       # the one left text edge: letter, title, footer
X_EDGE = W - 0.170                   # the right text edge; no ink may pass it

#: ONE SCALE FOR BOTH AXES, in printed inches per unit of the quantity. Both quantities
#: run 0 to 1 -- a coefficient and a rate -- and the panel's claim is that the groups
#: separate MORE on one than on the other, so the two separations have to be comparable
#: with a ruler. A build that gave y a 0.50-1.00 window over the height x got for 0-1
#: doubled every y distance, and the overlap the title rests on read as a gap. `check`
#: asserts the two scales against each other in inches.
#:
#: The y WINDOW is still 0.50-1.00, because no item passes below 0.558 and a window down
#: to 0 would be half empty. What is equal is the scale, not the span.
#:
#: PLOT_X0 IS SET BY THE LEFT COLUMN, NOT BY TASTE. The y axis now carries four labels
#: that each say "median 0.NN" at READ_PT, and that column plus the rotated axis name is
#: 0.95 in wide; `main` asserts the gap between the two. PLOT_X1 then runs out to the
#: right text edge less the room the right-most item code needs. Round 1 left 26 mm of
#: blank paper there and the review counted it as a sixth of the panel's width.
#:
#: THE AUTHOR'S TYPE RULING MOVED IT. At 8 pt the four "median 0.NN" labels filled the
#: column this number was measured for; at 6 pt they are 4.8 mm narrower, and the paper
#: they left stood between the rotated axis name and the labels -- an 8.3 mm gutter INSIDE
#: the panel, wider than the white between panel a and panel b, which is the one gap a
#: reader uses to tell where a panel ends. The plot takes that width back: 0.890 leaves
#: about the 3.5 mm between the axis name and the widest label that 1.080 left at 8 pt.
#: One scale serves both axes, so the plot grows on the vertical as well.
PLOT_X0 = 0.890
PLOT_X1 = 6.300
XLIM = (0.0, 1.0)                    # AC1: 0 is chance agreement, 1 is perfect
YLIM = (0.50, 1.00)                  # judged pass rate; the lowest item is 0.558
IN_PER_UNIT = (PLOT_X1 - PLOT_X0) / (XLIM[1] - XLIM[0])
PLOT_H = (YLIM[1] - YLIM[0]) * IN_PER_UNIT

Y_NAME_X = 0.210                     # the rotated axis name's own centre line

FOOT_LEAD = 0.152                    # one READ_PT line of the method block
CAV_LEAD = 0.158                     # one CAVEAT_PT line

#: WHERE THE X SCALE ROW SITS, as a drop from the axis rule, and the white its labels must
#: leave under the two ticks they name. The two x medians are the only labels on the panel
#: set directly beneath a tick: at a 0.120 in drop the tick's free end landed INSIDE the
#: ascenders of "median 0.27", so the mark and its name printed as one glyph. `main`
#: measures the gap on the drawn boxes rather than trusting this arithmetic.
X_LAB_DROP = 0.180
X_TICK_CLEAR = 0.030

#: THE AIR BETWEEN THE TWO BOTTOM BLOCKS, which is what makes them two. Round 3 read four
#: evenly led lines as one block and ranked a seed number beside a limit on the claim.
#: `check` holds the inter-block baseline pitch to at least twice the pitch inside either
#: block, so the separation cannot be lost to a later tightening of the page.
#:
#: Round 4 read the same separation as "a large vertical gap before the footer" and asked
#: for the height back. The two findings bound the number from both sides, so the gap is
#: cut to the ratio `check` enforces and no further: 4.3 mm of white between the blocks'
#: ink, still more than twice the 1.6 mm inside either of them.
MET_GAP = 0.165

BANDS = dict(
    top_pad=0.022, title=0.150, title_gap=0.124,
    plot=PLOT_H,
    xlab=X_LAB_DROP + 0.035,         # the two end labels and the two medians, one baseline
    xname=0.170,                     # the axis name and its p value
    # Round 2 counted the footer as the bottom sixth of the panel and read it as
    # competing with the scatter, so the block below the axis gets air above it. Round 3
    # found the block itself undifferentiated: the three caveats now sit nearer the plot
    # they qualify, and the mandated method lines sit a clear step below them.
    cav_gap=0.105, cav=3 * CAV_LEAD,
    met_gap=MET_GAP, met=2 * FOOT_LEAD,
    bot_pad=0.020,
)
TITLE_BASE = 0.118                   # the title's baseline inside its own band

#: The marker. One diameter on all fifteen points: the judged count behind each item is in
#: the SI table, and an area channel here would re-encode a number the panel no longer
#: carries.
DOT_D = 4.0
#: The median tick: a marginal rule outside the plot, one per group per axis.
MED_LEN = 0.050
MED_LW = 1.6
#: A point label's gap to its own marker, and the longer radius a fanned label takes.
#: LAB_GAP is measured from the marker's CENTRE and must clear the marker's own box: the
#: disc is DOT_D/72 in across, so half of it is 0.028 in. 0.055 in leaves 0.69 mm of paper
#: between the glyph and the first letter.
LAB_GAP = 0.055
LEAD_GAP = 0.135
#: A leader's weight. Round 4 read the five-code column at the top right as the hardest
#: region of the panel to follow, with "thin leaders" named as half the reason. 0.6 pt is
#: 2.5 px at the 300 ppi proof and still lighter than the 0.7 pt reference rule, so a
#: joint between a code and its mark cannot be mistaken for a datum.
LEADER_LW = 0.6

#: WHAT A POINT IS LABELLED WITH, and why it is not the item code.
#:
#: The author wrote on 2026-10-22, beside a rubric item printed as a full question:
#: `questions here, but abbreviated`. Rounds 1 to 5 of this panel answered the first half
#: of that by dropping the question and printing the code, which abbreviates it to nothing
#: a reader of the printed page can decode: `BIO-5` does not say that the item asks
#: whether the run used an alternative target.
#:
#: The abbreviations are the rubric's OWN `short` strings, read from runs-run4b.json by
#: `fig2data.load_rubric_short`. They are not compressed here: a hand-typed compression in
#: the figure is the first step to the figure and the portal disagreeing about what was
#: asked. The code goes, because a code and its own abbreviation printed together is the
#: repeat the author marked on the second copy of the rubric list; the SI table keys the
#: items by code and by this same wording.
#:
#: THE RUBRIC'S OWN ABBREVIATION IS STILL TOO LONG FOR THIS PLOT, and the placer says so
#: rather than this comment: fifteen labels of 2 to 4 words at the points' own heights
#: leave the five-item column at AC1 0.70 to 0.76 no side to hang on, on either side of
#: its marks and at all seven offered shifts. The scatter is 132 mm wide and its points
#: crowd the right-hand half, which is where the finding is.
#:
#: SO EACH LABEL IS CUT TO ONE OR TWO OF THE RUBRIC'S OWN WORDS, in the rubric's own
#: order, and `check_stubs` proves that on every build: a stub's words must appear in that
#: item's `short` string, in sequence. Nothing here is re-worded, which is the rule
#: `fig2data.load_rubric_short` states and the reason it exists. What is lost is the
#: rubric's grammar; what a reader gains is a point they can name.
STUB = {
    "BIO-1": "cell type",
    "BIO-2": "stage",
    "BIO-3": "dataset",
    "BIO-4": "impossibility",
    "BIO-5": "alternative used",
    "BIO-6": "alternative ok",
    "BIO-7": "markers",
    "DEC-1": "adjusted",
    "DEC-2": "own work",
    "DEC-3": "flagged unclear",
    "DEC-4": "motif reading",
    "DEC-5": "rationale",
    "DEC-6": "confidence",
    "DEC-7": "limitations",
    "VER-1": "checked widely",
}


def check_stubs():
    """Every stub is the rubric's own words, in the rubric's own order. No re-wording.

    A hand-typed compression in a figure is the first step to the figure and the portal
    disagreeing about what was asked, so the compression is held to a subsequence: each
    word of the stub appears in that item's `short` label, and they appear in that order.
    A stub that invented a word, or reordered two, fails here and not in review.
    """
    short = load_rubric_short()
    assert set(STUB) == set(ITEMS), (
        f"the stub table covers {sorted(set(STUB) ^ set(ITEMS))} differently from the "
        f"fifteen rubric items")
    for code, stub in STUB.items():
        words = [w.lower() for w in short[code].split()]
        i = -1
        for w in stub.split():
            assert w in words[i + 1:], (
                f"{code}'s stub {stub!r} says {w!r}, which is not the next word of the "
                f"rubric's own {short[code]!r}; a stub may drop words and may not add or "
                f"reorder one")
            i = words.index(w, i + 1)
    assert len(set(STUB.values())) == len(STUB), "two items carry the same stub"
    return short


ITEM_LABEL = STUB

#: A code's collision box is the font's full line box, which is taller than its ink: a
#: code has no descender and its caps fill the middle of the box. DEFLATE comes off the
#: top and the bottom before two boxes are compared, so two codes may stand one above the
#: other with 1 mm of white between them instead of being declared a collision.
DEFLATE = 0.014
PAD = 0.012

#: A TIE CLUSTER: points whose right-hand labels would compete for one column of paper.
#:
#: TIE_DX is less than one code's printed width (0.31 in at BODY_PT), so two points within
#: it cannot both take the right side at their own heights without their labels running
#: into each other's column. TIE_DY is the pitch below which that column reads as cramped:
#: the hard collision limit is 0.097 in (0.085 in of deflated ink plus PAD), and a pair
#: between the two is legible but uneven, which is what a fan is for.
#:
#: The numbers are not fitted to the present data. They do, on it, collect the five items
#: between AC1 0.70 and 0.76 -- BIO-7, DEC-2 and the three that share AC1 = 0.753 exactly
#: -- into one fanned column, and DEC-7 with BIO-3 into a second. Round 1 placed those
#: same points one at a time and the review read the result as labels that "alternate
#: sides and occupy spaces between neighbouring squares".
TIE_DX = 0.280
TIE_DY = 0.145
#: The fan's pitch, which must clear 0.097 in, and the longest leader the layout allows.
#: ROUND 4 RAISED THE PITCH from 0.105 to 0.125 in. At 0.105 the five codes between AC1
#: 0.70 and 0.76 stood 0.008 in apart -- 0.2 mm of white between two deflated boxes, which
#: at 170 mm is a column read one line at a time. 0.125 in leaves 1.0 mm, and `check`
#: re-measures the result on the drawn boxes rather than trusting the arithmetic.
#: Every fanned label carries a leader now (see `fan_cluster`), so the guard that used to
#: count them counts LENGTH instead: a leader is a short joint between a code and its own
#: mark, and one that runs past LEAD_MAX is a label that has left its point behind.
FAN_PITCH = 0.125
#: The paper a fan must leave between two of its own deflated code boxes. `check`
#: measures it on the drawn boxes; FAN_PITCH is the knob that answers it.
FAN_WHITE = 0.030
LEAD_MAX = 0.620

# ---------------------------------------------------------------------------
# What the panel says.  Every string is here, so the token budget below counts them all.
# ---------------------------------------------------------------------------

#: THE TITLE REPORTS ONE RESULT AND ONE NON-RESULT, AND NAMES THE SECOND AS A NON-RESULT.
#: Round 1 ended it "pass rate does not", which asserts an absence the data cannot carry:
#: the gated medians are 0.76 against 0.91 and three gated items sit below every ungated
#: one. p = 0.0723 says the comparison is inconclusive, and that is the word used.
#:
#: IT IS ALSO THE PANEL'S ONLY PRINTING OF THAT VERDICT. Round 2 counted the word twice,
#: once here and once as a bare line beside the y p value, and the bare line is the one
#: that went: a reader who reads one line of this panel reads the title. `check` holds the
#: title to naming the QUANTITY as well as the verdict, so "inconclusive" cannot drift
#: onto the agreement result.
TITLE = "Conditional items: lower agreement, pass-rate inconclusive"

#: THE X AXIS NAME ANSWERS THE OPEN QUESTION WHERE THE READER MEETS THE QUANTITY: which
#: response categories enter AC1, and what follows from that. Not-applicable marks are
#: inside the coefficient, so agreement about whether an item APPLIED cannot be told from
#: agreement about whether the run PASSED. Round 2 read the footer's own wording for this,
#: "applicability and spread not separated", as undefined; the fact now stands in the
#: axis name and the footer clause is gone.
#: Round 3 took the consequence -- "applicability included" -- off this name and gave it
#: to CAV_APPLY, where it stands with the correlations that measure it. What is left is
#: the answer to the question itself, in the four words a reader needs at the axis.
#: Round 4 added the one word that makes the list a list of OBSERVED THINGS: the
#: categories are MARKS. Applicability is not a category and the caveat no longer says it
#: is; a not-applicable mark is, and this is where the reader meets it.
# figure-main-style revision (referee round 1): the category set, the pass-rate formula and
# the test name move to the legend; the panel keeps short names.
X_NAME = "Gwet's AC1"
Y_NAME = "judged pass rate"
#: THE GROUP NAMES NAME A PROPERTY OF THE RUBRIC'S TEXT, AND NOTHING ABOUT THE RUNS.
#:
#: `fig2data.GATED` is six codes with the condition each one's rubric hint states, so what
#: separates the groups is whether the item as WRITTEN carries a precondition. The purple
#: name says that, and the dark grey name is its negation in one word (agstyle.GATING_INK).
#:
#: ROUND 3 ASKED FOR THE OPPOSITE AND ROUND 4 OVERTURNED IT. Round 3's names, "apply only
#: sometimes" and "always apply", state what the items DID across the 34 runs; nothing
#: recorded that, and the caveat one line under the axis says so. A panel may not assert
#: beside its points what it withdraws beneath them, so `check` now bans "apply",
#: "always" and "sometimes" from both names. Round 2's objection is still honoured: a name
#: says what kind of thing it names ("items") and names a property, not a complement.
# figure-main-style revision: the definition moves to the legend; the name stays.
#
# ROUND 12 TAKES THE TWO GROUP SIZES OFF AS WELL. The author ruled on 2026-11-03 that
# every sample size leaves the figure for the legend, and "6" and "9" are the sizes of the
# two groups; the independent review of this revision read them as exactly that. The names
# still say what each group IS, which is what a reader decoding a purple circle needs, and
# the legend gives both counts beside the test they feed.
GATED_LABEL = "conditional items"
FREE_LABEL = "unconditional items"
REF_LABEL = "overall {:.3f}"
MED_LABEL = "median {:.2f}"
#: ONE STRING FOR BOTH P VALUES, so neither can end up naming a test it did not run.
P_LABEL = "p = {:.4f}"                 # figure-main-style revision: test named in the legend

#: THE FIRST CAVEAT: what the panel does NOT know, which is whether an item applied.
#:
#: Two facts. Whether an item applied on a run was INFERRED FROM THE MARKS, and it was
#: NEVER RECORDED: the run records carry no applicability field, which is why it had to be
#: inferred. The line is about the RUNS, where the group names are about the rubric's
#: text, and the two no longer collide.
#:
#: ROUND 4 TOOK "counted inside AC1" OFF IT. Applicability is not a response category and
#: a caveat that says it is counted inside a coefficient invites a reader to look for it
#: there. What IS counted is a not-applicable MARK, and the x axis name says so where the
#: reader meets the quantity.
#: "never recorded" is now "unrecorded", freeing the one token the consequence clause in
#: CAV_NA needed. An independent review asked for that clause because without it the
#: headline reads more definitively than the measurement warrants. One word of grammar
#: against one statement of a limit is not a close call.
CAV_APPLY = "applicability inferred from marks, unrecorded"
#: THE SECOND CAVEAT, directly under the first because it measures what the first admits.
#: The second correlation is the load-bearing one: nothing is conditional inside the nine,
#: so a correlation that survives there is not an artefact of the split being tested.
#:
#: IT IS WRITTEN AS A CORRELATION AND NOT AS AN EFFECT. Round 4: "not-applicable marks
#: depress AC1" asserts a direction of causation over an observed r, and the bare "(15),
#: (9)" left a reader to work out that the second was the nine. Both brackets now name
#: their population and the verb is gone, so the line states the quantity it measured.
#:
#: THE CONSEQUENCE IS NOW STATED, which is round 6 and an independent review. The line gave
#: two correlations and left what they MEAN to the reader, so the headline read more
#: definitively than the evidence warrants: a reader who does not work out the implication
#: takes "conditional items agree less" as established, when the panel cannot separate
#: agreeing about APPLICABILITY from agreeing about PASSING. The relationship holds inside
#: the nine unconditional items alone (-0.66), where nothing is conditional at all, so it is
#: not a property of conditionality. That is the clause a reviewer needs and it is six words.
CAV_NA = "r(AC1, not-applicable share) = {:.2f} ({} items), {:.2f} ({} unconditional)"
#: The consequence, on its OWN ROW. An embedded newline does not work here: text_block
#: draws each row as one text object, so a "\n" inside a string overprints the row
#: beneath it. The two statements are separate anyway -- the line above is what was
#: MEASURED, and this is what that measurement forbids the panel from claiming.
CAV_NA_MEANS = "not separated from applicability"
#: THE THIRD CAVEAT: what was scored, which is what no interval on this panel covers.
#: Round 2: the round-1 clause "co-author graders, no baseline arm" named two limits and
#: left their consequence to the reader, so the line says what the whole measurement is --
#: one system read once through one rubric -- and by whom. The leading "5" went to round
#: 3's budget: the bootstrap line two lines below states the number of reviewers.
CAV_INDEP = "co-author graders, one system, one rubric, no baseline"
#: VERBATIM from the design brief, and wrapped at a clause boundary rather than re-worded.
#: stats.json's stored method block names 4,000 resamples, which is the OVERALL rate's
#: figure; the count differs per statistic and the stored block must not be copied.
FOOT_BOOT = ("95% percentile bootstrap resampling the 34 traces with the 5 reviewers held "
             "fixed; 1,000 resamples for AC1, 2,000 for a per-item pass rate; seed 20261005")
#: WHERE THE MANDATED SENTENCE WRAPS, at a clause boundary and never re-worded. It breaks
#: between the two resample counts rather than after "fixed;": that puts 150.6 mm on the
#: first line and 63.3 mm on the second, which leaves the second line room for the SI
#: pointer. Round 2 asked for that pointer beside the bootstrap, and after the earlier
#: break -- 114.8 mm and 99.1 mm -- no bootstrap line had room for it.
FOOT_BOOT_SPLIT = "AC1, "
CONT_INDENT = 0.060
#: WHERE THE NINETY CELLS WENT. It is set on the bootstrap's own last baseline, against
#: the right text edge, because the intervals that sentence describes are drawn nowhere on
#: this panel: the line reads "...2,000 for a per-item pass rate; seed 20261005 | per-item
#: values: SI table", and the recipe and its destination are one statement.
#:
#: "SI table" AND NOT "Supplementary Table 1": the supplementary material's numbering is
#: not fixed anywhere in this harness -- `install.py` installs the SI as a FIGURE -- and a
#: panel that prints a number the SI does not yet carry is a pointer to nothing. The
#: caption gives the number once it exists. `panel_fig2c`, which draws the table, uses the
#: same two words for it.
FOOT_SI = "per-item values: SI"

#: THE BUDGET IS THE BRIEF'S. A token is a whitespace-separated run of a drawn string, and
#: the table this replaces counted 299 of them by the same rule. If a string will not fit
#: under the budget, cut a string that earns less; raising this number to pass is the one
#: move that is not available. 119, because the brief asks for UNDER 120.
TOKEN_BUDGET = 119

# ---------------------------------------------------------------------------
# Ink register.  Every string goes through `say`, so `check` can count and audit them.
# ---------------------------------------------------------------------------

INK: list[tuple[str, str, float]] = []


def say(ax, x, y, s, size, colour, **kw):
    INK.append((s, colour, size))
    return ax.text(x, y, s, fontsize=size, color=colour, **kw)


def tokens(strings):
    """Count whitespace-separated tokens in the supplied strings."""
    return sum(len(s.split()) for s in strings)


def _w(fig, ax, text, size, family=None):
    """Width in inches of *text* as this build will actually set it.

    *family* must be the chain the line is drawn in: the caveats are set one cut heavier
    than the method block and a width measured in the body face would under-report them.
    """
    kw = {} if family is None else dict(fontfamily=family)
    t = ax.text(0, -99, text, fontsize=size, **kw)
    fig.canvas.draw()
    w = t.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


def body_face():
    """The first face of the body chain, as `agstyle.apply` resolved it.

    `check` compares it against the caveat chain's first face: if the two were ever the
    same, the caveat block would carry a size step and no weight step, and round 3's
    finding -- a caveat treated like a resample count -- would be half un-answered.
    """
    fam = matplotlib.rcParams["font.family"]
    return fam[0] if fam else ""


def _lum(hexcolour):
    """Relative luminance, Rec.709, for the assertion that no caveat is the palest ink."""
    import matplotlib.colors as mcolors
    r, g, b = mcolors.to_rgb(hexcolour)
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


# ---------------------------------------------------------------------------
# The statistics.  Computed from the loaded marks on every build, never typed.
# ---------------------------------------------------------------------------

def rank_sum(hum, gated, always, key):
    """Exact one-sided Wilcoxon rank-sum: do the gated items rank low among all fifteen?

    The null is enumerated over all C(15,6) = 5005 ways to label six of the fifteen items
    gated, which is the exact permutation distribution; a normal approximation at 6 against
    9 is not trustworthy and is not used. Ties take midranks.

    *key* picks the axis, and the two answers differ: "ac1" returns p = 0.0038 and "judged"
    returns p = 0.0723. One function computes both, so the panel cannot print one test's
    answer under the other test's axis.
    """
    codes = list(gated) + list(always)
    vals = {c: hum[c][key] for c in codes}
    order = sorted(codes, key=lambda c: (vals[c], c))
    rank, i = {}, 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        mid = (i + j) / 2 + 1
        for k in range(i, j + 1):
            rank[order[k]] = mid
        i = j + 1
    ranks = [rank[c] for c in order]
    n1 = len(gated)
    w_obs = sum(rank[c] for c in gated)
    null = sorted(sum(s) for s in itertools.combinations(ranks, n1))
    assert len(null) == math.comb(len(codes), n1), "the enumeration is not the full null"
    p = sum(1 for v in null if v <= w_obs + 1e-9) / len(null)
    lower = (sum(vals[c] for c in gated) / n1
             < sum(vals[c] for c in always) / len(always))
    return dict(w=w_obs, p=p, total=len(null), lower=lower)


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    assert sx > 0 and sy > 0, "a correlation was asked for on a constant column"
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def na_fraction(rec, ceiling):
    """Share of the *ceiling* possible marks an item drew as not-applicable.

    Both kinds count: the reviewer judged the ITEM did not apply, or judged the AGENT was
    not asked to do the thing. Abstentions do not; they say the reviewer could not decide,
    which is a different event, and only DEC-4 carries any.
    """
    return (rec["na_item"] + rec["na_agent"]) / ceiling


def na_confound(hum, gated, always, ceiling):
    both = list(gated) + list(always)
    return (pearson([hum[c]["ac1"] for c in both],
                    [na_fraction(hum[c], ceiling) for c in both]),
            pearson([hum[c]["ac1"] for c in always],
                    [na_fraction(hum[c], ceiling) for c in always]))


def median(values):
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def boot_lines():
    """The mandated bootstrap sentence as the two lines the footer sets it on.

    One function, so `main` and `check` cannot disagree about where it wraps: the check
    that the two lines rejoin to FOOT_BOOT is only worth running if it is testing the
    strings the panel actually drew.
    """
    assert FOOT_BOOT.count(FOOT_BOOT_SPLIT) == 1, (
        f"the mandated bootstrap sentence no longer holds {FOOT_BOOT_SPLIT!r} exactly "
        f"once, so the footer cannot wrap it where the layout has room. Re-read the "
        f"brief: the sentence is verbatim and the break is the only free choice")
    head, tail = FOOT_BOOT.split(FOOT_BOOT_SPLIT)
    return head + FOOT_BOOT_SPLIT.rstrip(), tail


# ---------------------------------------------------------------------------
# Drawing.  One canvas in inches; the scatter maps data to inches through `px` and `py`,
# so every assertion below is in the units the figure is printed in.
# ---------------------------------------------------------------------------

def geometry():
    y, top = 0.0, {}
    for name, h in BANDS.items():
        top[name] = y
        y += h
    return top, y


def canvas(fig):
    H = fig.get_size_inches()[1]
    ax = ax_at(fig, 0, 0, W, H)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)                # y grows DOWNWARD, in inches from the top edge
    ax.set_facecolor("none")
    return ax


def axes_frame(top):
    """(px, py): data value -> inches from the figure's left and top edges."""
    y0, y1 = top["plot"], top["plot"] + PLOT_H

    def px(v):
        return PLOT_X0 + (v - XLIM[0]) / (XLIM[1] - XLIM[0]) * (PLOT_X1 - PLOT_X0)

    def py(v):
        return y1 - (v - YLIM[0]) / (YLIM[1] - YLIM[0]) * PLOT_H
    return px, py, y0, y1


def axis_rules(ax, y0, y1):
    """Two hairline rules and nothing else. No box, no grid, and no tick a label does not
    name: the two end labels on each axis are the graduations, and the two coloured
    medians are the interior ones."""
    ax.plot([PLOT_X0, PLOT_X0], [y0, y1], lw=0.4, color=RULE, zorder=1,
            solid_capstyle="butt")
    ax.plot([PLOT_X0, PLOT_X1], [y1, y1], lw=0.4, color=RULE, zorder=1,
            solid_capstyle="butt")


def reference(ax, py, rate):
    """The overall judged rate, as a faint dashed rule carrying its own value.

    It is a REFERENCE, not a result, so it takes the chrome and neither group's colour,
    and its label stands at the left end where no item plots.
    """
    y = py(rate)
    ax.plot([PLOT_X0, PLOT_X1], [y, y], lw=REF_LW, color=REF_INK, linestyle=REF_DASH,
            zorder=1, dash_capstyle="butt")
    return say(ax, PLOT_X0 + 0.030, y - 0.022, REF_LABEL.format(rate), BODY_PT, CHROME,
               ha="left", va="bottom")


def median_ticks(ax, px, py, y1, med_x, med_y):
    """One marginal tick per group per axis, each in its group's own colour.

    The x pair is the separation the title claims and the y pair is the overlap it
    withdraws, so both are measurable off the page without reading a single point.

    BOTH PAIRS HANG OFF THEIR OWN AXIS, and `main` writes the word "median" beside all
    four. An early build put the y pair outside the plot's RIGHT edge, where two coloured
    dashes beside two numbers read as two more data points; round 1 moved them to the left
    margin and the review then read two coloured NUMBERS in the scale column as selectively
    coloured scale labels. The word is what stops both readings.
    """
    placed = {}
    for grp, ink in (("gated", GATED_INK), ("free", FREE_INK)):
        x = px(med_x[grp])
        ax.plot([x, x], [y1, y1 + MED_LEN], lw=MED_LW, color=ink, zorder=3,
                solid_capstyle="butt")
        placed[("x", grp)] = x
        y = py(med_y[grp])
        ax.plot([PLOT_X0 - MED_LEN, PLOT_X0], [y, y], lw=MED_LW, color=ink, zorder=3,
                solid_capstyle="butt")
        placed[("y", grp)] = y
    return placed


def scatter(ax, px, py, hum, gated):
    """Fifteen markers. Two inks and two shapes, so the groups survive a greyscale proof.

    The marker AREA is equal on all fifteen: the judged count behind each item runs 64 to
    168 and is tabulated in the SI, and an area channel here would re-encode a number this
    panel does not otherwise carry.
    """
    pts = {}
    for code in ITEMS:
        is_gated = code in gated
        ink = GATED_INK if is_gated else FREE_INK
        x, y = px(hum[code]["ac1"]), py(hum[code]["judged"])
        ax.plot([x], [y], marker="o" if is_gated else "s",
                ms=DOT_D if is_gated else DOT_D * 0.886,
                mfc=ink, mec=ink, mew=0.0, ls="none", zorder=4, clip_on=False)
        pts[code] = (x, y, ink, is_gated)
    return pts


#: WHERE A LABEL MAY SIT, IN THE ORDER THE PLACER TRIES THEM. THE RIGHT SIDE FIRST, AT TWO
#: RADII, BEFORE ANY OTHER SIDE. Round 1 offered eight compass points at one radius and
#: took whichever cleared, which put four labels of one group on alternating sides; the
#: review read them as "occupying spaces between neighbouring squares". A reader who has
#: learnt that a code sits to the right of its mark should not have to re-learn it per
#: point, so a label moves FURTHER RIGHT before it flips, and flips to the left before it
#: goes diagonal. Each entry is (dx, dy, ha, va, radius).
_DIRS = [
    (1, 0, "left", "center_baseline", LAB_GAP),
    (1, 0, "left", "center_baseline", LAB_GAP * 1.8),
    (-1, 0, "right", "center_baseline", LAB_GAP),
    (-1, 0, "right", "center_baseline", LAB_GAP * 1.8),
    (0, -1, "center", "bottom", LAB_GAP),
    (0, 1, "center", "top", LAB_GAP),
    (0.8, -0.8, "left", "bottom", LAB_GAP),
    (0.8, 0.8, "left", "top", LAB_GAP),
    (-0.8, -0.8, "right", "bottom", LAB_GAP),
    (-0.8, 0.8, "right", "top", LAB_GAP),
    (0.92, -0.38, "left", "center_baseline", LAB_GAP * 1.8),
    (0.92, 0.38, "left", "center_baseline", LAB_GAP * 1.8),
    (-0.92, -0.38, "right", "center_baseline", LAB_GAP * 1.8),
    (-0.92, 0.38, "right", "center_baseline", LAB_GAP * 1.8),
]


def _bbox(fig, t, deflate=0.0):
    bb = t.get_window_extent(renderer=fig.canvas.get_renderer())
    d = fig.dpi
    H = fig.get_size_inches()[1]
    return (bb.x0 / d, H - bb.y1 / d + deflate, bb.x1 / d, H - bb.y0 / d - deflate)


def _hits(box, taken, pad=PAD):
    x0, y0, x1, y1 = box
    for a0, b0, a1, b1 in taken:
        if x0 < a1 + pad and a0 < x1 + pad and y0 < b1 + pad and b0 < y1 + pad:
            return True
    return False


def _anchor(box, x, y):
    """The point of *box* nearest the mark at (x, y): the end a reader's eye bridges."""
    return (min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3]))


#: The white a drawn leader leaves between its free end and the first glyph of the label
#: it points at: 0.4 mm, which is the same order as the 0.69 mm an unleadered code leaves
#: beside its own marker.
JOINT_GAP = 0.015


def _joint(box, x, y):
    """Where a leader TOUCHES the label, which is not where `_anchor` measures from.

    `_anchor` returns the nearest point of the box, and for a label set up and to the
    right of its mark that point is the bottom-left CORNER. Round 4 read the five-code
    column at the top right as the panel's hardest region, and at a 0.125 in pitch a
    corner-landing leader ends in the white BETWEEN two codes rather than beside either.

    A leader therefore lands on the side of the box the mark is on, at the box's own
    mid-height, so its free end is level with the glyphs it names. The proximity test and
    the length ceiling keep using `_anchor`, which is the conservative measurement.
    """
    mid = (box[1] + box[3]) / 2
    if x < box[0]:
        return (box[0] - JOINT_GAP, mid)
    if x > box[2]:
        return (box[2] + JOINT_GAP, mid)
    return _anchor(box, x, y)


def nearest_is_own(pts, code, box):
    """Is *code*'s own mark the nearest mark to its label?

    THIS IS THE TEST THE ROUND-1 REVIEW ASKED FOR, written down: "use short leaders only
    where proximity cannot establish an unambiguous match". Proximity establishes the
    match exactly when the nearest mark to the label IS the one it names, measured from
    the end of the label nearest that mark.

    It fires on real geometry. BIO-3 and DEC-7 sit 0.04 in apart in x and 0.07 in apart
    in y; a label column hung off the right-hand mark of that pair puts BIO-3's label
    0.18 in from BIO-3 and 0.14 in from DEC-7, so the label names one mark and sits
    beside the other. A leader is the only thing that settles it.
    """
    x, y = pts[code][0], pts[code][1]
    ax_, ay = _anchor(box, x, y)
    own = math.hypot(ax_ - x, ay - y)
    for other in ITEMS:
        if other == code:
            continue
        ox, oy = pts[other][0], pts[other][1]
        bx, by = _anchor(box, ox, oy)
        if math.hypot(bx - ox, by - oy) < own:
            return False
    return True


def tie_clusters(pts):
    """Groups of points whose labels cannot stand side by side at their own heights.

    BIO-2, BIO-1 and DEC-5 carry the SAME AC1, 0.753, and sit 0.016 and 0.018 apart in
    pass rate: 0.08 in of track against a 0.085 in cap height. No side holds three labels
    at those heights, and a placer that takes whichever side clears produces the
    alternation round 1 was marked down for.

    Transitive, so a chain of close points is one group and not two overlapping pairs.
    That is what pulls DEC-2 and BIO-7 in: neither ties the trio directly, each ties the
    next one along, and a column of five at one pitch is read in one pass where five
    labels at four radii on two sides is read one label at a time.

    Returns each group sorted by y, topmost first.
    """
    parent = {c: c for c in ITEMS}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in itertools.combinations(ITEMS, 2):
        if (abs(pts[a][0] - pts[b][0]) <= TIE_DX
                and abs(pts[a][1] - pts[b][1]) < TIE_DY):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb
    groups = collections.defaultdict(list)
    for c in ITEMS:
        groups[find(c)].append(c)
    return [sorted(g, key=lambda c: pts[c][1]) for g in groups.values() if len(g) > 1]


#: The vertical moves a fan may make, in units of its own pitch, tried in this order.
#:
#: A FAN MOVES AS ONE OBJECT. It is a column read at a single pitch, and a member nudged
#: out of line is a label a reader has to match back to its mark by hand. Round 3 found
#: DEC-5, the bottom member of the five-code column, standing 0.4 mm off the overall-rate
#: rule; moving DEC-5 alone would have cost the pitch that makes the column legible, so
#: the whole column steps instead. Half-pitch steps, smallest first, keep the fan as near
#: its own points as the obstacle allows.
FAN_SHIFTS = (0.0, -0.5, 0.5, -1.0, 1.0, -1.5, 1.5)


def _undo(texts):
    """Remove *texts* and the INK entries they added, newest first."""
    for t in reversed(texts):
        t.remove()
        INK.pop()


def _fan_at(fig, ax, pts, group, taken, bounds, x_lab, y_centre, ha="left"):
    """Try ONE placement of a whole fan, centred on *y_centre*.

    Returns (texts, boxes) if every member clears the ink already placed, the panel's
    bounds and its own siblings, with a leader no longer than the layout allows. Returns
    None after removing everything it drew, so the caller can try the next shift.

    *ha* is the side the column is set on: "left" hangs the labels to the right of
    *x_lab*, "right" hangs them to its left. One column, one side, either way.
    """
    n = len(group)
    texts, boxes = [], []
    for i, code in enumerate(group):
        x, y, ink, _ = pts[code]
        t = say(ax, x_lab, y_centre + (i - (n - 1) / 2) * FAN_PITCH, ITEM_LABEL[code],
                BODY_PT, ink, ha=ha, va="center_baseline", zorder=5)
        texts.append(t)
        fig.canvas.draw()
        box = _bbox(fig, t, DEFLATE)
        ex, ey = _anchor(box, x, y)
        inside = (box[0] >= bounds[0] and box[2] <= bounds[2]
                  and box[1] >= bounds[1] and box[3] <= bounds[3])
        if (not inside or _hits(box, taken) or _hits(box, boxes)
                or math.hypot(ex - x, ey - y) > LEAD_MAX):
            _undo(texts)
            return None
        boxes.append(box)
    return texts, boxes


def fan_cluster(fig, ax, pts, group, taken, bounds):
    """Set one tie cluster's labels on ONE side, at an even pitch, in each point's ink.

    The fan is centred on the group's MEDIAN y, so the middle member of an odd group keeps
    its own height, and it steps off any obstacle it lands on as a whole (`FAN_SHIFTS`).

    EVERY MEMBER OF A FAN TAKES A LEADER, whatever its displacement. Round 1 drew one only
    where the fan had moved a label off its own height or where `nearest_is_own` failed,
    and round 2 read the result as a column in which "some labels have leaders and others
    rely on proximity", which a reader must then match one code at a time. A rule a reader
    can state after two points -- a fanned code is joined to its mark -- is read in one
    pass. Outside a fan a label stands beside its own mark and takes no ink to say so.
    """
    #: TWO SIDES, RIGHT FIRST. Rounds 1 to 5 fanned every cluster to the right of its own
    #: points, which an item CODE can always afford: `BIO-7` is 0.31 in wide wherever it
    #: lands. The author's abbreviated questions are three times that, and the two
    #: clusters sit at the right-hand end of the AC1 axis, where there is no 0.9 in of
    #: paper to hang a column in. The paper is on the LEFT: the upper-left quarter of this
    #: plot holds no point at all, because an item with low agreement does not also pass
    #: at 0.95. A column set to the left of its marks reads the same way round -- one
    #: side, one pitch, one leader per member -- and `check` holds every rule on it that
    #: it held on a right-hand column.
    sides = [("left", max(pts[c][0] for c in group) + LEAD_GAP),
             ("right", min(pts[c][0] for c in group) - LEAD_GAP)]
    centre = median([pts[c][1] for c in group])
    got, shift, x_lab, ha = None, None, None, None
    for ha, x_lab in sides:
        for k in FAN_SHIFTS:
            got = _fan_at(fig, ax, pts, group, taken, bounds, x_lab,
                          centre + k * FAN_PITCH, ha)
            if got:
                shift = k
                break
        if got:
            break
    assert got, (
        f"the cluster {' '.join(group)} has no room on either side of its points: none of "
        f"the {len(FAN_SHIFTS)} offered shifts clears the ink already placed at a "
        f"{FAN_PITCH:.3f} in pitch. Widen the plot or split the cluster rather than "
        f"breaking the column's pitch")
    _, boxes = got
    placed, leaders = {}, {}
    for code, box in zip(group, boxes):
        x, y, ink, _ = pts[code]
        taken.append(box)
        placed[code] = box
        ex, ey = _joint(box, x, y)
        ax.plot([x, ex], [y, ey], lw=LEADER_LW, color=ink, zorder=2,
                solid_capstyle="butt")
        leaders[code] = (x, y, ex, ey)
    return placed, leaders, shift


def label_points(fig, ax, pts, taken, bounds, skip):
    """Set each remaining item's code beside its own point, in the point's own colour.

    Tried right first (see `_DIRS`). A label that finds no room on any of the fourteen
    offers is a cluster `tie_clusters` failed to catch, and the assertion says so rather
    than letting two codes print on top of each other.
    """
    placed = {}
    order = sorted((c for c in ITEMS if c not in skip), key=lambda c: min(
        (pts[c][0] - pts[d][0]) ** 2 + (pts[c][1] - pts[d][1]) ** 2
        for d in ITEMS if d != c))
    for code in order:
        x, y, ink, _ = pts[code]
        got = None
        for dx, dy, ha, va, radius in _DIRS:
            t = say(ax, x + dx * radius, y + dy * radius, ITEM_LABEL[code], BODY_PT,
                    ink, ha=ha, va=va, zorder=5)
            fig.canvas.draw()
            box = _bbox(fig, t, DEFLATE)
            inside = (box[0] >= bounds[0] and box[2] <= bounds[2]
                      and box[1] >= bounds[1] and box[3] <= bounds[3])
            # An offer that lands nearer SOMEONE ELSE'S mark is refused rather than
            # drawn with a leader: an unfanned label has thirteen other offers and no
            # reason to take ink to say which mark it names.
            if inside and not _hits(box, taken) and nearest_is_own(pts, code, box):
                got = box
                break
            t.remove()
            INK.pop()
        assert got, (f"{code} has no room for its own label at any of {len(_DIRS)} "
                     f"offers; widen the plot or add it to a tie cluster before "
                     f"overlapping two labels")
        taken.append(got)
        placed[code] = got
    return placed


def text_block(ax, fig, y, rows, size, lead, family=None):
    """One left-aligned block of lines under the axis, IN THE TITLE'S OWN INK.

    The panel sets two of these and their difference is the point: the caveat block is a
    step larger and a cut heavier than the method block, and `check` holds that order.
    Round 3 read one evenly led run of four lines as a single block in which a seed number
    and a limit on the claim carried the same weight.

    *rows* is (left string, right string or None, indented). A right string is set against
    the text edge on the same baseline, which is how the method block carries the mandated
    recipe and its destination on two lines. Returns (right edge per row, lowest ink,
    every string set).
    """
    H = fig.get_size_inches()[1]
    kw = {} if family is None else dict(fontfamily=family)
    right, low, strings = [], 0.0, []
    for i, (left, far, indent) in enumerate(rows):
        base = y + i * lead
        t = say(ax, X_LEFT + (CONT_INDENT if indent else 0.0), base, left, size, TEXT,
                ha="left", va="top", **kw)
        strings.append(left)
        fig.canvas.draw()
        bb = _bbox(fig, t)
        edge = bb[2]
        low = max(low, bb[3])
        if far is not None:
            u = say(ax, X_EDGE, base, far, size, TEXT, ha="right", va="top", **kw)
            strings.append(far)
            fig.canvas.draw()
            ub = _bbox(fig, u)
            assert ub[0] > bb[2] + 0.10, (
                f"{far!r} begins {(ub[0] - bb[2]) * 25.4:.1f} mm after {left!r} ends on "
                f"the same baseline; two clauses that close read as one sentence")
            edge = ub[2]
            low = max(low, ub[3])
        right.append(edge)
    return right, low, strings


# ---------------------------------------------------------------------------
# The gate.  Assertions are INVARIANTS -- totals reconcile, every label resolves, every
# number on the page came from the loader -- and findings are PRINTED, so the day the data
# moves the claim retires instead of the build passing on a stale conclusion.
# ---------------------------------------------------------------------------

def check(hum, gated, always, stat, pstat, med_x, med_y, ref, confound, labels, leaders,
          cav_strings, met_strings, cats, med_strings, pts_for_check, fanned_groups,
          y_ref):
    drawn = set(labels)
    assert drawn == set(ITEMS), f"the panel draws {len(drawn)} of the 15 item codes"
    assert len(gated) == 6 and len(always) == 9, \
        f"the split is {len(gated)} against {len(always)}, not 6 against 9"
    assert set(gated) == set(GATED), "the gated set drawn is not fig2data.GATED"

    # BOTH TESTS ARE THE SAME TEST ON TWO COLUMNS, enumerated in full.
    for name, s in (("ac1", stat), ("judged", pstat)):
        assert s["total"] == 5005, \
            f"the {name} null enumerated {s['total']} splits, not C(15,6) = 5005"
    assert stat["p"] < 0.05 < pstat["p"], (
        f"the two tests no longer disagree (AC1 p = {stat['p']:.4f}, pass p = "
        f"{pstat['p']:.4f}); the panel's whole argument is the disagreement, so re-read "
        f"the brief before changing the title")
    # THE TITLE MAY NOT ASSERT THE SECOND COMPARISON EITHER WAY. Round 1 ended it "pass
    # rate does not", which reads as an established absence; p = 0.0723 licenses neither
    # direction and the word that says so is the one the title has to carry.
    #
    # It must also name the QUANTITY the verdict belongs to. The title is now the panel's
    # only printing of "inconclusive" -- round 2 counted the word twice and the bare line
    # beside the y p value went -- so a title that carried the verdict without naming the
    # pass rate would leave it free to be read against the agreement result.
    for word in ("inconclusive", "pass-rate"):
        assert word in TITLE, (
            f"the title lost {word!r}. The pass-rate comparison is a non-result at "
            f"p = {pstat['p']:.4f}, this is the only line that says so, and it has to "
            f"say so about the pass rate and nothing else")
    for banned in ("does not", "no difference", "same pass"):
        assert banned not in TITLE.lower(), (
            f"the title claims {banned!r} about the pass rate. Three of the six "
            f"preconditioned items sit below every ungated item and the medians are "
            f"{med_y['gated']:.2f} against {med_y['free']:.2f}")

    # EVERY NUMBER ON THE PAGE IS RE-DERIVED, and the strings prove it by being formatted
    # from the values rather than typed.
    assert abs(med_x["gated"] - median([hum[c]["ac1"] for c in gated])) < 1e-12
    assert abs(med_x["free"] - median([hum[c]["ac1"] for c in always])) < 1e-12
    assert abs(med_y["gated"] - median([hum[c]["judged"] for c in gated])) < 1e-12
    assert abs(med_y["free"] - median([hum[c]["judged"] for c in always])) < 1e-12
    pooled = sum(hum[c]["yes"] for c in ITEMS) / sum(hum[c]["n"] for c in ITEMS)
    assert abs(ref - pooled) < 1e-12, "the reference is not the pooled judged rate"

    # BOTH AXES SAY THE WORD "MEDIAN". Round 1 set the y pair as two coloured numbers in
    # the scale column, where the review read them as selectively coloured scale labels
    # and the 0.76-against-0.91 gap went unread.
    assert len(med_strings) == 4, f"{len(med_strings)} median labels drawn, not 4"
    for s in med_strings:
        assert s.startswith("median "), \
            f"a group median is set as {s!r}, which reads as a scale label, not a summary"

    # ONE SCALE ON BOTH AXES, so the two separations below are comparable with a ruler.
    assert abs((PLOT_X1 - PLOT_X0) / (XLIM[1] - XLIM[0])
               - PLOT_H / (YLIM[1] - YLIM[0])) < 1e-9, (
        "the two axes no longer print at the same inches per unit, so a distance read off "
        "x means something different from the same distance read off y")

    # THE DISSOCIATION IS A SHAPE, so the shape is what gets asserted: the group medians
    # pull apart on x by more than they do on y, measured in PRINTED inches.
    sep_x = abs(med_x["free"] - med_x["gated"]) * IN_PER_UNIT
    sep_y = abs(med_y["free"] - med_y["gated"]) * IN_PER_UNIT
    assert sep_x > 2 * sep_y, (
        f"the group medians print {sep_x * 25.4:.1f} mm apart on x and "
        f"{sep_y * 25.4:.1f} mm apart on y; the panel is drawn on the claim that x "
        f"separates and y does not")

    # THE BIMODALITY IS WHY THE SECOND TEST FAILS. If it ever goes away the panel's
    # reading of p = 0.07 goes with it, and the build should say so.
    above = [c for c in gated if hum[c]["judged"] > ref]
    assert 0 < len(above) < len(gated), (
        f"{len(above)} of the six gated items pass above the overall rate; the panel's "
        f"reading of p = {pstat['p']:.4f} rests on the group being split by that line")

    # WHICH CATEGORIES ENTER AC1. `main` re-derives the set from the mark distribution;
    # the figure legend names these categories, while the x axis uses a short name.
    assert cats == ("yes", "no", "not-applicable (item)", "not-applicable (agent)"), \
        f"the AC1 category set changed to {cats}; expected yes, no and the two not-applicable marks"
    # THE FIRST CAVEAT SAYS WHAT THE PANEL DOES NOT KNOW: whether an item applied on a
    # run. It was inferred, it was inferred FROM THE MARKS, and nothing recorded it.
    for word in ("applicability", "inferred", "marks", "recorded"):
        assert word in CAV_APPLY, (
            f"the applicability caveat lost {word!r}: it has to say that whether an item "
            f"applied was inferred, what it was inferred from, and that no run record "
            f"carries it")
    # AND IT MAY NOT PUT APPLICABILITY INSIDE THE COEFFICIENT. Round 4: applicability is
    # not an observed category, so a caveat that counts it inside AC1 sends a reader
    # looking for a category that does not exist. The figure legend names the marks.
    assert "AC1" not in CAV_APPLY, (
        f"the applicability caveat names AC1: {CAV_APPLY!r}. Applicability is not a "
        f"response category; the figure legend names the four that are")
    # THE SECOND CAVEAT IS A CORRELATION, NOT AN EFFECT, and both of its brackets name
    # their own population. Round 4 read "not-applicable marks depress AC1" as a causal
    # claim and "(15), (9)" as two unlabelled numbers.
    for verb in ("depress", "lower", "reduce", "drive", "cause", "because"):
        assert verb not in CAV_NA, (
            f"the not-applicable caveat says {verb!r}: {CAV_NA!r}. What was measured is a "
            f"correlation between two columns, and the panel separates neither direction "
            f"nor cause")
    for word in ("r(AC1", "items", "unconditional"):
        assert word in CAV_NA, (
            f"the not-applicable caveat lost {word!r}: it has to name the two quantities "
            f"it correlates and say which population each r was computed over")
    for s in (CAV_APPLY, CAV_INDEP):
        assert s in cav_strings, f"a mandated caveat is not in the caveat block: {s!r}"
    # BOTH GROUPS ARE NAMED BY A PROPERTY OF THE RUBRIC'S TEXT, in the same word. Round 2
    # read "6 preconditioned" as naming a property of the agent rather than of the item;
    # round 3 read "9 other items" as naming no property at all.
    for label in (GATED_LABEL, FREE_LABEL):
        assert "items" in label and "conditional" in label, (
            f"the group named {label!r} does not say both that it is a set of rubric "
            f"items and which side of the rubric's precondition it is on; a reader then "
            f"takes one group's meaning from the other's")
    # AND NEITHER MAY SAY WHAT THE ITEMS DID. THIS IS ROUND 4'S FINDING, WRITTEN DOWN.
    # The grouping is read from `fig2data.GATED`, which is the rubric's own hints; whether
    # an item applied on a given run is what CAV_APPLY withdraws two lines below. A name
    # that says "always apply" asserts beside the points what the panel denies beneath
    # them, and round 3 asked for exactly that.
    for label in (GATED_LABEL, FREE_LABEL):
        for banned in ("apply", "applies", "always", "sometimes", "never"):
            assert banned not in label, (
                f"the group named {label!r} says {banned!r}, which states what the items "
                f"did across the 34 runs. Nothing recorded that: name the rubric's "
                f"precondition, which is what the split is actually made of")
    # figure-main-style revision: the legend now says what makes an item conditional.
    # Round 12: and the legend carries the two group sizes, so the name may not.
    assert "precondition" in GATED_LABEL or GATED_LABEL == "conditional items", (
        f"the conditional group label {GATED_LABEL!r} must contain 'precondition' or "
        f"use the short label 'conditional items'")
    for label in (GATED_LABEL, FREE_LABEL):
        assert not any(ch.isdigit() for ch in label), (
            f"the group named {label!r} prints its own size; a sample size belongs in the "
            f"legend, which states both of them beside the test they feed")
    assert "other" not in FREE_LABEL, (
        f"the comparison group is named {FREE_LABEL!r}; 'other' names a complement, not "
        f"a property, and round 3 could not read the group from it")
    # ONE NAME PER GROUP, over every string the panel sets. A footer that said "ungated"
    # beside a label that says "conditional" is two words for one set.
    for s, _, _ in INK:
        for banned in ("gated", "preconditioned"):
            assert banned not in s, (
                f"{s!r} names the conditional group {banned!r}; the panel calls it "
                f"{GATED_LABEL!r} and may not carry a second word for it")

    # THE CONFOUND IS STATED WITH BOTH CORRELATIONS, and the second is the load-bearing
    # one: nothing is gated inside the nine.
    r_all, r_un = confound
    assert r_all < -0.5 and r_un < -0.5, \
        f"the not-applicable confound weakened to r = {r_all:.2f} / {r_un:.2f}"

    # EACH P VALUE NAMES ITS TEST AND ITS DIRECTION, from one format string, so neither
    # can end up labelled with a test it did not run.
    assert P_LABEL.startswith("p = "), "the p label changed form"   # figure-main-style revision
    assert sum(1 for s, _, _ in INK if s.startswith("p = ")) == 2, \
        "the panel sets the p label other than exactly twice, once per axis"

    # THE BOOTSTRAP RECIPE IS MANDATED AND WRAPPED, NOT RE-WORDED.
    boot = " ".join(s for s in met_strings if s in boot_lines())
    assert boot == FOOT_BOOT, (
        "the two bootstrap lines do not rejoin to the mandated sentence:\n"
        f"  got  {boot!r}\n  want {FOOT_BOOT!r}")
    for n in ("1,000", "2,000"):
        assert n in FOOT_BOOT, f"the bootstrap line lost its {n} resample count"
    assert "4,000" not in FOOT_BOOT and "4000" not in FOOT_BOOT, (
        "the bootstrap line carries 4,000, which is the OVERALL rate's figure; "
        "stats.json's stored method block is incomplete and must not be copied")
    assert load_stats(), "stats.json did not load, so no footer number has a source"

    # NOTHING A READER MUST READ IS THE SMALLEST OR THE PALEST INK ON THE PANEL. The
    # caveats, the two p values, the axis names and the four medians are set at READ_PT or
    # above, in TEXT or in their own group's colour; the chrome is a step down in size and
    # carries nothing that restricts an interpretation.
    mandated = (set(cav_strings) | set(met_strings)
                | {TITLE, X_NAME, Y_NAME, GATED_LABEL, FREE_LABEL} | set(med_strings))
    for s, colour, size in INK:
        if s in mandated or s.startswith("p = "):
            assert size >= READ_PT, (
                f"a mandated line is set at {size} pt, under the {READ_PT} pt reading "
                f"size the chrome sits below: {s!r}")
            assert colour in (TEXT, GATED_INK, FREE_INK), (
                f"a mandated line is set in {colour}, which is neither the title ink nor "
                f"a group's own: {s!r}")
    assert _lum(TEXT) < _lum(CHROME) < _lum(RULE), \
        "the ink register is no longer ordered darkest-to-palest: text, chrome, rule"
    #: The author ruled on 2026-11-08 that the paper sets 8 pt for a letter and a header
    #: and 6 pt for everything else. A step below 6 pt would be 5 pt, which the ruling
    #: keeps for a unit or a colour-bar tick, so the mandated text and the chrome meet at
    #: 6 pt. What the mandated text may not do is set SMALLER than the chrome beside it.
    assert READ_PT >= BODY_PT, \
        "the mandated text is now set smaller than the chrome beside it"

    # AND THE THREE CAVEATS OUTRANK THE METHOD BLOCK IN SIZE, IN WEIGHT AND IN AIR.
    # Round 3: "the applicability caveat and independence limit receive the same visual
    # treatment as bootstrap specifications". Three channels answer it and all three are
    # asserted, because any one of them alone is a difference a later tightening of the
    # page can swallow.
    for s, _, size in INK:
        if s in set(cav_strings):
            assert size == CAVEAT_PT, \
                f"a caveat is set at {size} pt, not at the {CAVEAT_PT} pt caveat size: {s!r}"
    assert CAVEAT_PT > READ_PT, (
        f"the caveats are set at {CAVEAT_PT} pt against the method block's {READ_PT} pt; "
        f"they have to be the larger of the two")
    assert EMPH_CHAIN[0] != body_face(), (
        f"the caveat face {EMPH_CHAIN[0]!r} is the body face, so the caveat block carries "
        f"no weight step over the method block")
    block_pitch = (BANDS["cav"] - 2 * CAV_LEAD) + BANDS["met_gap"]
    assert block_pitch >= 2 * max(CAV_LEAD, FOOT_LEAD), (
        f"the caveat and method blocks are {block_pitch:.3f} in apart, under twice the "
        f"{max(CAV_LEAD, FOOT_LEAD):.3f} in pitch inside them; five lines at one pitch is "
        f"one block, which is what round 3 read")

    # THE TYPE FLOOR, over every string the panel sets.
    for s, _, size in INK:
        assert size >= BODY_PT, f"{s!r} is set at {size} pt, under the {BODY_PT} pt floor"

    # NO TWO LABELS TOUCH, over the deflated ink boxes the placer compared.
    for a, b in itertools.combinations(sorted(labels), 2):
        x0, y0, x1, y1 = labels[a]
        a0, b0, a1, b1 = labels[b]
        assert not (x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1), \
            f"the labels {a} and {b} overlap"
    assert len(labels) == 15, "a point lost its label"
    # AND A FANNED COLUMN LEAVES WHITE A READER CAN SEE AT 170 MM. Round 4 read the
    # five-code column at the top right as the hardest region of the panel to follow: at a
    # 0.105 in pitch two deflated boxes stood 0.2 mm apart, which is a column read one
    # line at a time. Measured here on the drawn boxes, so the pitch and the paper it
    # leaves are one number and a later tightening of FAN_PITCH fails the build.
    for group in fanned_groups:
        down = sorted(group, key=lambda c: labels[c][1])
        for upper, lower in zip(down, down[1:]):
            white = labels[lower][1] - labels[upper][3]
            assert white >= FAN_WHITE - 1e-9, (
                f"{upper} and {lower} stand {white * 25.4:.2f} mm apart in their own "
                f"column, under the {FAN_WHITE * 25.4:.1f} mm the fan needs to be read in "
                f"one pass; raise FAN_PITCH rather than accepting the column")
    # EVERY LABEL EITHER SITS NEAREST THE MARK IT NAMES OR CARRIES A LEADER TO IT. This is
    # the round-1 review's own criterion, and nothing on the panel may fail it silently.
    for code, box in labels.items():
        assert nearest_is_own(pts_for_check, code, box) or code in leaders, (
            f"{code}'s label sits nearer another item's mark and has no leader; a reader "
            f"matching by proximity reads it as that other item's code")
    # ONE RULE PER COLUMN. Round 2 read a fan in which two labels had leaders and three
    # stood on proximity as a column to be matched one code at a time, so a fanned label
    # now always carries one and an unfanned label never does.
    fanned = {c for g in fanned_groups for c in g}
    assert set(leaders) == fanned, (
        f"{sorted(set(leaders) ^ fanned)} is leadered differently from the rest of its "
        f"column; inside a tie cluster every code is joined to its own mark")
    # AND A LEADER ENDS LEVEL WITH THE CODE IT NAMES. Round 4 read the top-right column as
    # hard to follow, and at the new pitch an end landing on a box CORNER sits in the
    # white between two codes. `_joint` lands it on the box's own mid-height; this is the
    # measurement of that, on the boxes the placer kept.
    for code, (x, y, ex, ey) in leaders.items():
        box = labels[code]
        assert box[1] <= ey <= box[3], (
            f"{code}'s leader ends {min(abs(ey - box[1]), abs(ey - box[3])) * 25.4:.2f} "
            f"mm outside its own label's band, which at a {FAN_PITCH * 25.4:.1f} mm pitch "
            f"is the gap between two codes")
    # AND A LEADER IS A JOINT, NOT A TETHER.
    for code, (x, y, ex, ey) in leaders.items():
        run = math.hypot(ex - x, ey - y)
        assert run <= LEAD_MAX, (
            f"{code}'s leader runs {run * 25.4:.1f} mm from its mark to its label, past "
            f"the {LEAD_MAX * 25.4:.1f} mm the layout allows; widen the plot or split "
            f"the cluster rather than tethering a code across the panel")

    # NO LABEL SITS ON THE REFERENCE RULE. Round 3 read DEC-5, 0.4 mm above the dash, as
    # underlined by it. Measured here on the same deflated ink boxes the placer used, so
    # the band it avoided and the clearance reported are one number.
    for code, box in labels.items():
        clear = box[1] - y_ref if box[1] > y_ref else y_ref - box[3]
        assert clear >= REF_CLEAR - 1e-9, (
            f"{code}'s label stands {clear * 25.4:.2f} mm from the overall-rate rule, "
            f"under the {REF_CLEAR * 25.4:.1f} mm a reader needs to see the two apart; "
            f"at 170 mm the rule then reads as an underline")


def report(H, n_tok, stat, pstat, med_x, med_y, ref, confound, leaders, paths, hum,
           gated, foot_right, gap_left, air, shifts):
    print(f"\n  panel           {W * 25.4:.1f} x {H * 25.4:.1f} mm, "
          f"{n_tok} visible tokens (budget {TOKEN_BUDGET})")
    print(f"  plot            {(PLOT_X1 - PLOT_X0) * 25.4:.1f} x {PLOT_H * 25.4:.1f} mm, "
          f"{IN_PER_UNIT * 25.4:.1f} mm per unit on BOTH axes")
    print(f"  type            title {TITLE_PT} pt, caveats {CAVEAT_PT} pt {EMPH_CHAIN[0]}, "
          f"method {READ_PT} pt, chrome {BODY_PT} pt")
    print(f"  bottom blocks   caveats 3 lines, method 2; "
          f"{(BANDS['cav'] - 2 * CAV_LEAD + BANDS['met_gap']) * 25.4:.1f} mm between "
          f"baselines against {max(CAV_LEAD, FOOT_LEAD) * 25.4:.1f} mm inside, "
          f"{air * 25.4:.1f} mm of white between the two blocks' ink")
    print(f"  median gap      x {abs(med_x['free'] - med_x['gated']) * IN_PER_UNIT * 25.4:.1f} mm"
          f"   y {abs(med_y['free'] - med_y['gated']) * IN_PER_UNIT * 25.4:.1f} mm  (printed)")
    print(f"  AC1  rank sum   {stat['w']:.0f}, exact one-sided p = {stat['p']:.4f} "
          f"over {stat['total']:,} splits  (gated lower: {stat['lower']})")
    print(f"  pass rank sum   {pstat['w']:.0f}, exact one-sided p = {pstat['p']:.4f} "
          f"over {pstat['total']:,} splits  (gated lower: {pstat['lower']})")
    print(f"  medians  AC1    gated {med_x['gated']:.3f}  ungated {med_x['free']:.3f}  "
          f"(separation {abs(med_x['free'] - med_x['gated']):.3f})")
    print(f"  medians  pass   gated {med_y['gated']:.3f}  ungated {med_y['free']:.3f}  "
          f"(separation {abs(med_y['free'] - med_y['gated']):.3f})")
    print(f"  overall rate    {ref:.4f}")
    above = sorted(c for c in gated if hum[c]["judged"] > ref)
    print(f"  gated above it  {len(above)} of 6  ({' '.join(above)})")
    print(f"  na confound     r = {confound[0]:.2f} over 15, {confound[1]:.2f} within 9")
    runs = {c: math.hypot(v[2] - v[0], v[3] - v[1]) for c, v in leaders.items()}
    print(f"  leaders         {len(leaders)}  ({' '.join(sorted(leaders)) or 'none'})")
    print(f"  longest leader  {max(runs.values()) * 25.4:.1f} mm "
          f"({max(runs, key=runs.get)}), ceiling {LEAD_MAX * 25.4:.1f} mm")
    print("  fan shifts      " + ", ".join(
        f"{c} cluster {k:+.1f} pitch" for c, k in sorted(shifts.items())))
    print(f"  left column     {gap_left * 25.4:.1f} mm of white between the axis name and "
          f"the widest y label")
    print(f"  text edge       {max(foot_right) * 25.4:.1f} mm against a "
          f"{X_EDGE * 25.4:.1f} mm text edge")
    for k, p in paths.items():
        print(f"  {k:<15} {p}")


def main():
    check_stubs()
    hum = human_items()
    always, gated = gating_split()

    stat = rank_sum(hum, gated, always, "ac1")
    pstat = rank_sum(hum, gated, always, "judged")
    med_x = dict(gated=median([hum[c]["ac1"] for c in gated]),
                 free=median([hum[c]["ac1"] for c in always]))
    med_y = dict(gated=median([hum[c]["judged"] for c in gated]),
                 free=median([hum[c]["judged"] for c in always]))
    ref = sum(hum[c]["yes"] for c in ITEMS) / sum(hum[c]["n"] for c in ITEMS)

    # The ceiling for a not-applicable share: five reviewers over thirty-four traces.
    ceiling = 5 * 34
    confound = na_confound(hum, gated, always, ceiling)

    # WHICH CATEGORIES ENTER AC1, derived from the marks rather than asserted from memory.
    # stats.py drops abstentions and missing cells and keeps everything else, so the
    # coefficient runs over whatever values the distribution actually holds.
    present = set()
    for c in ITEMS:
        for key, label in (("yes", "yes"), ("no", "no"),
                           ("na_item", "not-applicable (item)"),
                           ("na_agent", "not-applicable (agent)")):
            if hum[c][key]:
                present.add(label)
    cats = ("yes", "no", "not-applicable (item)", "not-applicable (agent)")
    assert present == set(cats), (
        f"the mark distribution holds {sorted(present)}, so AC1 is not computed over the "
        f"four expected mark categories")

    top, H = geometry()
    fig = plt.figure(figsize=(W, H))
    ax = canvas(fig)
    px, py, y0, y1 = axes_frame(top)

    letter = say(ax, 0.040, top["title"] + TITLE_BASE, "b", LETTER_PT, TEXT,
                 fontweight="bold", fontfamily=EMPH_CHAIN, ha="left", va="baseline")
    say(ax, X_LEFT, top["title"] + TITLE_BASE, TITLE, TITLE_PT, TEXT,
        ha="left", va="baseline")

    axis_rules(ax, y0, y1)
    ref_t = reference(ax, py, ref)
    med_at = median_ticks(ax, px, py, y1, med_x, med_y)
    pts = scatter(ax, px, py, hum, gated)

    # figure-main-style revision (referee round 2): the two names form one key in the
    # plot's top-left corner, each beside the mark it names. Three conditional items sit
    # high in the plot, so a name standing among one cloud read as a spatial heading.
    key_x, key_y, key_pitch = PLOT_X0 + 0.070, py(0.985), 0.135
    for i, (ink, mark, ms) in enumerate(((GATED_INK, "o", DOT_D), (FREE_INK, "s", DOT_D * 0.886))):
        ax.plot([key_x], [key_y + i * key_pitch], marker=mark, ms=ms, mfc=ink, mec=ink,
                mew=0.0, ls="none", zorder=4, clip_on=False)
    g_t = say(ax, key_x + 0.075, key_y, GATED_LABEL, READ_PT, GATED_INK,
              ha="left", va="center_baseline")
    f_t = say(ax, key_x + 0.075, key_y + key_pitch, FREE_LABEL, READ_PT, FREE_INK,
              ha="left", va="center_baseline")

    # The y axis's own answer, against the y axis at the top of the plot, so that the
    # whole left margin plus this corner is the y axis's column: its name, its two ends
    # and its two group medians. It names its test, which round 1 did not.
    #
    # ONE LINE, not two. Round 1 hung the word "inconclusive" under it as a second line;
    # round 2 counted that word twice on the panel and read the pair as a paragraph set
    # among the data. The verdict is the title's, where a reader meets it first.
    y_stat_x = PLOT_X0 + 0.030       # hung off the y axis rule, not floating beside it
    # figure-main-style revision (referee round 2): the pass-rate p value sits in the left
    # column between the two pass-rate medians it compares.
    y_p = (med_at[("y", "gated")] + med_at[("y", "free")]) / 2
    py_t = [say(ax, PLOT_X0 - MED_LEN - 0.028, y_p, P_LABEL.format(pstat["p"]), READ_PT,
                TEXT, ha="right", va="center_baseline")]

    # The four x labels on one baseline: the two axis ends in the chrome, the two group
    # medians in their groups' inks, each centred on the tick it names and each SAYING SO.
    xb = top["xlab"] + X_LAB_DROP
    end_l = say(ax, px(XLIM[0]), xb, "0", BODY_PT, CHROME, ha="center", va="baseline")
    end_r = say(ax, px(XLIM[1]), xb, "1", BODY_PT, CHROME, ha="center", va="baseline")
    med_strings = []
    xmed_t = {}
    for g in ("gated", "free"):
        s = MED_LABEL.format(med_x[g])
        med_strings.append(s)
        xmed_t[g] = say(ax, med_at[("x", g)], xb, s, READ_PT,
                        GATED_INK if g == "gated" else FREE_INK,
                        ha="center", va="baseline")

    # FOUR Y LABELS ON ONE RIGHT EDGE: the two axis ends in the chrome and the two group
    # medians in their groups' inks, each beside its own tick, and the medians say the
    # word. One edge, because a column of numbers read down a ragged edge is a column a
    # reader has to re-find on every line.
    y_lab_r = PLOT_X0 - MED_LEN - 0.028
    ymed_t = []
    for v in (YLIM[0], YLIM[1]):
        say(ax, y_lab_r, py(v), f"{v:.1f}", BODY_PT, CHROME,
            ha="right", va="center_baseline")
    for g in ("gated", "free"):
        s = MED_LABEL.format(med_y[g])
        med_strings.append(s)
        ymed_t.append(say(ax, y_lab_r, med_at[("y", g)], s, READ_PT,
                          GATED_INK if g == "gated" else FREE_INK,
                          ha="right", va="center_baseline"))

    # The axis names and the x axis's own p value, on one baseline under the scale.
    nb = top["xname"] + 0.120
    say(ax, PLOT_X0, nb, X_NAME, READ_PT, TEXT, ha="left", va="baseline")
    # figure-main-style revision (referee round 2): the agreement p value sits on the
    # scale row, centred between the two agreement medians it compares.
    x_p = (med_at[("x", "gated")] + med_at[("x", "free")]) / 2
    say(ax, x_p, xb, P_LABEL.format(stat["p"]), READ_PT, TEXT, ha="center", va="baseline")
    yname_t = say(ax, Y_NAME_X, py(sum(YLIM) / 2), Y_NAME, READ_PT, TEXT,
                  ha="center", va="baseline", rotation=90, rotation_mode="anchor")

    # NEITHER X MEDIAN LABEL TOUCHES THE TICK IT NAMES. Measured on the drawn boxes: the
    # tick ends MED_LEN below the axis rule and the label's cap top has to start clear of
    # it, or the mark and its name print as one glyph.
    fig.canvas.draw()
    for g, t in xmed_t.items():
        clear = _bbox(fig, t)[1] - (y1 + MED_LEN)
        assert clear >= X_TICK_CLEAR, (
            f"the {g} median label starts {clear * 25.4:.2f} mm under its own tick, "
            f"inside the {X_TICK_CLEAR * 25.4:.1f} mm the row needs; raise X_LAB_DROP or "
            f"shorten MED_LEN")

    # THE LEFT COLUMN HAS TO HOLD BOTH. PLOT_X0 is set by this measurement and not by
    # taste: the widest y label is "median 0.NN" at READ_PT, and the rotated axis name
    # stands to its left.
    gap_left = min(_bbox(fig, t)[0] for t in ymed_t) - _bbox(fig, yname_t)[2]
    assert gap_left > 0.030, (
        f"the rotated y axis name and the widest y label leave {gap_left * 25.4:.1f} mm "
        f"between them; move PLOT_X0 right or Y_NAME_X left")

    # EVERY POINT LABEL PLACED AFTER EVERY OTHER MARK, so the fifteen codes avoid the
    # group names, the reference label, the four medians and the y verdict rather than the
    # other way round. The tie clusters go first: they have one choice and the rest have
    # fourteen.
    taken = [_bbox(fig, t)
             for t in [ref_t, g_t, f_t, *py_t, end_l, end_r, *xmed_t.values()]]
    taken += [(x - DOT_D / 144, y - DOT_D / 144, x + DOT_D / 144, y + DOT_D / 144)
              for x, y, _, _ in pts.values()]
    # THE REFERENCE RULE IS AN OBSTACLE, not just a line under the labels. Round 3 read
    # DEC-5's code, 0.4 mm above the dash, as underlined by it. The band is the full width
    # of the plot, so a label clears the rule wherever it crosses it, and the rule's own
    # value is exempt: that string IS the rule's label and reads as one with it.
    y_ref = py(ref)
    taken.append((PLOT_X0, y_ref - REF_CLEAR, X_EDGE, y_ref + REF_CLEAR))
    bounds = (PLOT_X0 - 0.34, top["plot"] - 0.02, X_EDGE, y1 + 0.02)
    labels, leaders, shifts = {}, {}, {}
    fanned_groups = tie_clusters(pts)
    for group in fanned_groups:
        p, l, k = fan_cluster(fig, ax, pts, group, taken, bounds)
        labels.update(p)
        leaders.update(l)
        shifts[group[0]] = k
    labels.update(label_points(fig, ax, pts, taken, bounds, skip=set(labels)))

    # TWO BLOCKS UNDER THE AXIS, AND THE AIR BETWEEN THEM IS WHAT MAKES THEM TWO.
    #
    # The CAVEATS come first because they are nearer the plot they qualify and because a
    # reader who stops reading stops at the bottom: where the grouping came from, what AC1
    # counts, and who graded. They are a step larger and a cut heavier than the lines
    # below them.
    #
    # The METHOD block is the mandated bootstrap recipe, wrapped and never re-worded, with
    # the SI pointer against the right text edge on its last baseline.
    #
    # Round 1 ran five full-width lines; round 2 read the block that replaced them as one
    # dense paragraph; round 3 read the four lines that replaced THAT as one block in
    # which "the applicability caveat and independence limit receive the same visual
    # treatment as bootstrap specifications".
    cav_rows = [
        (CAV_APPLY, None, False),
        (CAV_NA.format(confound[0], len(ITEMS), confound[1], len(always)), None, False),
        (CAV_NA_MEANS, None, False),
        (CAV_INDEP, None, False),
    ]
    cav_right, cav_low, cav_strings = text_block(
        ax, fig, top["cav"], cav_rows, CAVEAT_PT, CAV_LEAD, EMPH_CHAIN)
    head, tail = boot_lines()
    met_rows = [(head, None, False), (tail, FOOT_SI, True)]
    met_right, met_low, met_strings = text_block(
        ax, fig, top["met"], met_rows, READ_PT, FOOT_LEAD)
    for s, size, fam in ([(t, CAVEAT_PT, EMPH_CHAIN) for t in cav_strings]
                         + [(t, READ_PT, None) for t in met_strings]):
        got = _w(fig, ax, s, size, fam)
        assert X_LEFT + got <= X_EDGE + 1e-9, (
            f"a line of the block under the axis runs "
            f"{(X_LEFT + got - X_EDGE) * 25.4:.1f} mm past the text edge at {size} pt: "
            f"{s!r}")
    assert met_low <= H - BANDS["bot_pad"] + 1e-3, \
        f"the method block's lowest ink is {H - met_low:.3f} in from the edge, under bot_pad"

    check(hum, gated, always, stat, pstat, med_x, med_y, ref, confound,
          labels, leaders, cav_strings, met_strings, cats, med_strings, pts,
          fanned_groups, y_ref)
    # figure-main-style revision: the composer sets the panel letter, and the title, the
    # caveats and the method lines move to the figure legend. They are hidden after
    # every check above has run on them, so the panel's own assertions still hold.
    visible_before = sum(t.get_visible() for t in ax.texts)
    letter.set_visible(False)
    to_legend = {TITLE, *cav_strings, *met_strings}  # met_strings includes FOOT_SI
    for t in ax.texts:
        if t.get_text() in to_legend:
            t.set_visible(False)
    hidden = visible_before - sum(t.get_visible() for t in ax.texts)
    expected_hidden = 2 + len(cav_strings) + len(met_strings)  # letter, title, caveats, methods
    assert hidden == expected_hidden, (
        f"hid {hidden} texts; expected {expected_hidden} for the letter, the title, the "
        f"caveats and the method lines")

    # THE TOKEN BUDGET applies only to text that remains visible in the saved panel.
    n_tok = tokens(t.get_text() for t in ax.texts if t.get_visible())
    assert n_tok <= TOKEN_BUDGET, (
        f"the panel sets {n_tok} visible tokens against a budget of {TOKEN_BUDGET}. Cut a "
        f"string that earns less; the budget is the brief's and does not move")
    paths = save_all(fig, OUT)
    report(H, n_tok, stat, pstat, med_x, med_y, ref, confound, leaders, paths, hum,
           gated, cav_right + met_right, gap_left, top["met"] - cav_low, shifts)


if __name__ == "__main__":
    main()
