"""Figure 3 (SI) — everything Figure 2 drops, and the log-gaps Figure 1c no longer plots.

Five panels, 170 mm wide:

  a  human against simulated pass rate per rubric item, rows sorted by the difference.
     Exists for the three items where the simulated panel is 0.34-0.37 more lenient
     (BIO-5, DEC-1, BIO-6). The mark is a dot on the human rate with a bar running to the
     simulated rate, so the sign is carried by a bar rather than by which of two 1 mm
     circles is filled. A row whose bar is shorter than 1 mm of visible ink draws the dot
     as an OPEN RING, which says "too small to draw" where a filled dot says "no
     difference". Every row prints its signed difference AND the two n the difference
     rests on, one per population.
  b  pass rate by task tier, drawn as the tier's distance from the pooled rate, and the
     page's ONLY place where a tier rate is drawn. The title reports the widest deviation
     together with the number of traces it rests on, because the deviation alone is a
     maximum of nine and the panel draws no interval. The axis says what the statistic is:
     the rate is pooled over the tier's marks, not averaged over its traces. Dot area is
     the tier's human n, which is the page's ONLY dot-area scale; the header does not
     promise it, because seven of the nine neighbouring diameters differ by under 0.2 mm.
  c  the 34 per-trace pass rates, grouped into the nine tiers, on ITS OWN RULER, EVERY DOT
     AT ONE SIZE, and nothing in the strips that is not a trace. The two traces the title
     names print their own human n in brackets. Panels b and c run the same nine tiers in
     the same order, and panel c's header says so.
  d  the full mark distribution per item, rows sorted by human n, which puts the six
     gated items in one block at the foot and lets the title read off the picture. EVERY
     DRAWN WIDTH IS A COUNT: a one-mark segment prints as a 0.22 mm hairline, which is
     what one mark in 170 looks like.
  e  the six notochord rows at both log-gap conventions, with BOTH values printed per row
     under a header naming the convention. Figure 1c plots ln(T+0.1) - ln(B+0.1), the
     objective the optimiser actually ran on, and it takes the DARK dot, because it is the
     reading a reader arrives holding; every stored notochord artifact carries ln T - ln B,
     so without this panel a reader holding one of those files finds none of its numbers in
     the paper. Drawing both says what the convention costs, and the title prints it: the
     stored value runs 0.26 to 0.34 above Figure 1c's and reorders nothing. THE TWO DOTS
     ARE JOINED BY A 0.2 MM LEADER AND NOT BY A BAR, because the two ends are two formulae
     applied to one sequence and there is no interval between them. SIX ROWS, FIVE
     MOLECULES: the top two rows are one sequence scored twice, which the brace beside them
     states and the title counts.

Panels b and c carry no key ROW, so their headers and plots open 0.22 in higher than a's
and d's and their plots keep the shared bottom edge: their strips get the space the key
slot held, not the margin. What panel c has to key, it keys ON its header line, beside the
header, which costs no height. Their header strip sits on the KEY's own baseline, so the
two blocks of a page row open on one line.

THE CONTAMINATION STATEMENT SITS UNDER PANEL A, which is the only panel on the page that
draws a contaminated mark. It sat under panel c, 1.0 mm below panel c's own axis label and
88.6 mm below the column it describes, with panel d's note on the same baseline describing
panel d: the page taught that a note under a panel belongs to that panel and then broke
the rule, so 120 contaminated cells read as 120 of panel c's human cells. It names its
panels by letter rather than saying "these bars", because a line that can only be read in
place is the fault it is replacing. Panel d has no note at all now; the floor it described
is gone.

THREE NOTE LINES ON THE PLATE, and every one of them under panel a. The plate carried five,
59 words of sentences along four bottom edges, and the brief for this figure was labels.
What is left are the two quantities the page's own columns use — the pass rate and where
the contaminated marks are — and the four words under the contaminated column. A
DEFINITION goes to the caption: what "contaminated" means, and what T and B are. `main`
prints both for the caption to quote. Panel e's axis still says "log-gap, ln", because the
title and the key spell two formulae in ln and an axis reading "log-gap" rules out nothing.

One meaning for the accent
--------------------------
`NAVY` marks THE EXTREME EACH TITLE NAMES, and nothing else:

* panel a   the three widest gaps: their bar and their signed number.
* panel b   the widest tier, N, and the deviation printed beside it.
* panel c   the two lowest traces and their printed rates.
* panel e   nothing. Its title names no extreme, so the panel takes no accent.

EVERY KEY ON THE PAGE RUNS ONE SPACING, `KEY_PAD` under a millimetre from a glyph to its
own label and `KEY_GAP` two and a half between entries, and every glyph's ink starts at
its own origin. Panel a ran the two the other way round once the wedge's empty advance and
the dot's overhang were measured: the word "gated" sat 1.10 mm from the NEXT entry's glyph
and 2.21 mm from the wedge it names, while panel d, 110 mm away, grouped correctly. One
page cannot teach two grouping rules.

PANEL A'S KEY IS ONE RUN AT THAT ONE SPACING. Its accent entry was set apart from the
other three and right-aligned on the gap column, so the row ran 2.63, 2.63 and then
6.69 mm: a key groups by proximity and nothing else, so one key line read as two, and the
page carried three entry spacings against one stated `KEY_GAP`. The accent entry sits
SECOND now, after the grey dot-and-bar whose colour it varies, which puts the two
dot-and-bars together and the leftover width at the end of the row, where white reads as
margin. The ring's label is "bar < 1 mm": spelled out the four entries overran the gap
column's header by 1.7 mm, and the entry two places left already carries an arrow.

THE ACCENT ENTRY IS THE PANEL'S OWN DOT-AND-BAR IN NAVY, labelled "widest three". Unkeyed,
the three navy bars were the top three rows of the panel AND all three carry the gated
wedge, so the only rule the key offered was navy = gated. Three rows of agreement teach
that rule before BIO-4, BIO-7 and DEC-4 disprove it six rows down. An earlier build keyed
navy on a de-contamination tick, which named the colour for the wrong thing and read the
twelve grey bars as the contaminated ones; the fault there was the LABEL, not the act of
keying. A later one drew the entry as a bare navy rectangle, which dropped the dot every
navy mark in the panel carries and showed a third glyph the panel does not contain. ONE
GLYPH, TWO COLOURS. Panels b and c do not key the accent: each marks one or two dots whose
own printed value sits beside them and whose title names them.

Emphasis is LIGHTNESS, not hue. The accent blue sits at L* 46, lighter than the text it
was asked to outrank, so `NAVY` is that blue pulled to L* 30. `check_emphasis` asserts the
separation.

EMPHASIS IS NEVER SIZE, in any panel, and SIZE MEANS ONE THING ON ONE PANEL. Dot area is
the human n in PANEL B and nowhere else. Panel b's nine dots span 3.5 times in n (357 for
L down to 102 for N) and the tier the title calls a measurement rests on the fewest of all,
so drawn at one size the least-supported dot printed exactly as strongly as the best.
Panel c encoded the same quantity on its own reference, and two references for one channel
is one encoding with two meanings: 41 trace marks printed 0.93 mm wide here while the 102
tier marks containing them printed 0.76 mm in panel b, so the subset drew half again the
area of its own superset, and panel c's key read against panel b turned 357 marks into 97.
Inside panel c the channel did not resolve either, 34 traces over 41 to 70 marks reaching
the page at three fill widths across 0.34 mm of diameter. Panel c draws one size and prints
the two denominators its argument needs. The accent still marks the extreme each title
names, and it is a colour, which encodes no magnitude. Panel d runs a separate five-step
lightness ladder, which is a scale rather than an emphasis.

WHAT PANEL B'S AREA CHANNEL DELIVERS IS ONE COMPARISON, and its header no longer promises
more. The nine diameters measure 2.12, 2.12, 1.86, 1.78, 1.78, 1.61, 1.61, 1.44 and
1.27 mm, so seven of the eight neighbouring pairs differ by 0.03 to 0.17 mm, which no
reader resolves on paper. What survives is "L is the largest and N the smallest", which is
the comparison the title needs, and the count itself is printed in the column the header
sits over. The header reads "human n"; `main` states the mapping for the caption.

Panel b draws no band
---------------------
The earlier build shaded +/- ceil(max|tier - pooled|) and ruled both edges in the accent,
which is the visual grammar of an equivalence margin. The number was the data's own
maximum rounded up, so the check that the dots fell inside it could not fail, and the
widest dot sat on the rule it defined. There is no band now. The dots carry the spread,
the dashed zero rule carries the reference, and the widest tier prints its own deviation.

Panel c does NOT share panel a's ruler
--------------------------------------
Ranked left to right, the 34 traces climbed a diagonal and left two empty corners: the
panel spent a quarter of the page on 34 numbers at an ink fraction near one per cent.
Rank is also the one thing about a trace a reader cannot use. The traces are grouped into
their nine tiers instead, which spreads them across the plot at every height, says which
tier each low trace belongs to, and is the per-trace detail behind panel b.

The two panels stack in one page column and both plot a pass rate, which is exactly why
their rulers must not RHYME. Panel c used to take panel a's 0.50 / 0.75 / 1.00 ticks and
panel a's right edge, so the two 1.00 ticks sat on one vertical while the scales differed
by a factor of 1.62: a reader carrying panel a's ruler down that shared edge read panel c
about 0.10 low on every dot. Panel c now runs 0.58 to 1.00 with its own five ticks, opens
where its tier names end, and ends on the left block's right edge rather than panel a's
plot edge, so no vertical lines the two rulers up and the tick sets cannot be confused.
The width that buys is 65 mm of plot for 34 dots, and it squares the left block's ink with
the right block's, which is what fixes the gutter.

Two populations, three headers
------------------------------
Panel a draws SIMULATED marks and panels b, c and d draw HUMAN marks. The two populations
give different denominators for the same item, and they disagree in both directions
(BIO-5 is 88 simulated against 113 human, BIO-6 is 76 against 64), so a reader cannot
recover the rule from the pattern. Every column that prints a denominator names its own
population in its own header: "human judged n" and "contaminated of simulated n" in a,
"human n" in b, "human n of 170" in d, and "human n in brackets" on c's key line, which
names the only two denominators that panel prints.

ONE NAME FOR THE QUANTITY, qualified by its population. The two rate axes read "pass
rate, human and simulated" under a, whose dot is the human rate and whose bar cap the
simulated one, and "pass rate, human" under c. Set as "pass rate" under a and "human pass
rate" under c, one quantity carried two names inside one page column.

Panel a draws a DIFFERENCE, so it prints both: the +0.37 on BIO-5 is 0.929 on 88
simulated marks minus 0.559 on 113 human ones, and the page used to give the 88 alone.
Panel d prints the same human n, 130 mm away and in a different row order, which is not a
number a reader can pair with a row of panel a.

Contamination
-------------
5,100 simulated marks were collected and 120 of them are contaminated (12 run-item pairs
x 10 personas). `fig2data.simulated_items()` INCLUDES them, so panel a's bar does too.
Only 3,814 of the 5,100 marks are judged (a yes or a no), and only 105 of the 120
contaminated marks are judged. Panel a's right column prints the CONTAMINATED JUDGED
count over the SIMULATED JUDGED n, two numbers from one population, and the column's own
total is printed at its foot under a hairline rule. The header and the values now use one
separator, "of", so the column and its header cannot be read as different quantities.

The honesty statement sits UNDER THAT COLUMN, in three words: "included in the bars". It
was a page footer, set 150 mm below panel a at the foot of the whole figure and 2.2 mm
under panel e's axis label, so by proximity it read as panel e's note, and panel e is the
only panel on the page about sequence design rather than reviewer marks. The footer's two
other numbers restated the total already printed above it. How the 120 are composed
(12 run-item pairs x 10 personas, of 5,100 simulated marks) belongs to the legend, and
`main` prints it for the legend to quote.

`simulated_clean()` recomputes every rate without the contaminated marks, and `load`
asserts that the three widest gaps survive it. The bound belongs in the LEGEND, not on
the page: dropping all 105 contaminated judged marks moves the three gaps by at most
0.012, which is 0.6 mm on this ruler, and the other two move 0.0002 and nothing at all.
The build prints the bound so the legend can quote a measured number. Three ticks whose
whole range is under a millimetre were drawn once; two of them landed on the bar cap and
read as a clipping artifact, and together they took a third of the key.

Six of the fifteen items are gated: they apply only when the run did a particular thing.
Gating is reviewer-inferred (see `fig2data.GATED`). Panels a and d mark a gated item with
a wedge in the left margin, and EACH PANEL KEYS THE WEDGE AT THE HEAD OF ITS OWN KEY ROW.
Keyed once, in panel a, the definition sat 111 mm away in the other page column and above
a different plot, so panel d carried six marks a reader working through panel d alone
could not resolve. One word repeated once is cheaper than six unexplained glyphs.

Every drawn width in panel d is a count
---------------------------------------
This paragraph said the floor was gone while `D_FLOOR = 3` applied it, and the next edit
would have trusted the sentence. The floor IS gone now, and the code and this paragraph
were changed in one pass. Panel d used to draw a non-zero segment under three marks at
three and take the excess off the row's yes block, so that a one-mark sliver printed at
0.66 mm instead of 0.22. That inflates every small segment and makes the 0 / 85 / 170 axis
a false ruler for the dark block a reader actually measures: BIO-1 drew yes plus no as
163.9 marks while the column 12 mm to its left printed 168, and seven of the fifteen rows
carried the error (BIO-1 4.1 marks, BIO-3 3.1, BIO-2 2.2, DEC-7 2.1, VER-1 1.9, DEC-5 1.0,
DEC-6 0.1). The note under the axis named the rule and not its size. A one-mark segment
prints as a 0.22 mm hairline, which is what one mark in 170 looks like, the axis is a
ruler for every segment on every row, and `panel_d` asserts that each bar's judged part
equals the n printed beside it.

Panel e draws no interval
-------------------------
Every row used to be a 1.37 mm round-capped bar in panel a's own `QUIET_BAR`, with a dark
dot on one end and a pale dot on the other. That is the estimate-and-interval glyph, which
panel a keys 100 mm above as "human -> simulated", and a reader without the caption read
"random_seed_42: log-gap 1.40 to 1.72" as a range. There is no range: the two ends are two
formulae applied to ONE sequence. The mark is now two dots joined by a 0.2 mm leader, a
sixth of a dot and an eighth of panel a's bar, and the key names the leader and prints the
shift it spans. The key also moved: its two dots sat over the value columns, 11 to 80 mm
from the first mark they explain, and they now open on the plot's own left spine.

One repeated number in panel e, and five designs in its title
-------------------------------------------------------------
Panel e's top two rows print the same 1.725 because they are one molecule scored twice.
A brace joins them and names the reason, read off the FASTA rather than off the scores:
the two rows differ in T at the fourth decimal, and a table cannot tell oracle noise on
one sequence from two sequences that happen to score alike.

The TITLE counts the molecules, not the rows. "ranks the six designs" put a rank statement
over a set whose top two members are one sequence, which the brace 2 mm away contradicts;
five distinct sequences were ranked. `notochord_designs` counts the distinct sequences and
the title prints that count, so the two cannot drift apart.

Panel e ends on the page's right margin
---------------------------------------
Its columns are solved for right to left from the one string that has to land on the trim,
the note beside the brace. Laid out from a typed value column it stopped 27.2 mm short
while the rows above stopped 4.5 and 6.1 mm short, so the page's right edge stepped in by
21 mm at the last row. The plot takes whatever is left after the value column and its
header, and the header's width sets the gutter, because a header right-aligned on a narrow
column otherwise hangs over the plot.
"""
from __future__ import annotations

import sys

import os
#: The harness resolves its own location, so a build run from a git worktree reads
#: that worktree's assets and writes that worktree's figures. Before 2026-10-30 these
#: were absolute paths into the main checkout, so every worktree build silently wrote
#: into it and `assemble.py` could compose a panel another branch had just rebuilt.
_HERE = os.path.dirname(os.path.abspath(__file__))      # .../manuscript-figs/harness
_MFIGS = os.path.dirname(_HERE)                         # .../manuscript-figs
sys.path.insert(0, _HERE)

import collections
import csv
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, ACCENT, AGENT, FAMILY, OUTCOME, NAME,
                     BODY, SMALL, TINY, tidy)
import fig2data as F

apply()

OUT = os.path.join(_MFIGS, "figures/panel_figSI")

MM_PER_IN = 25.4


# ---------------------------------------------------------------------------
# Colour arithmetic.  Both endpoints of every blend come from agstyle (R10).
# ---------------------------------------------------------------------------

def mix(a, b, t):
    """Interpolate from colour *a* to colour *b* by *t*.

    `tint` only walks toward white, which raises lightness and lowers chroma together.
    A category that must get QUIETER without getting lighter is blended toward a grey
    instead, and one that must get darker is blended toward the text colour.
    """
    ra, ga, ba = mcolors.to_rgb(a)
    rb, gb, bb = mcolors.to_rgb(b)
    return (ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t)


def lstar(c):
    """CIE L* of a colour: how light it prints once the colour is taken away."""
    r, g, b = mcolors.to_rgb(c)
    f = lambda u: u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
    y = 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def chroma(c):
    """How loud a colour is, independent of how light it is."""
    r, g, b = mcolors.to_rgb(c)
    return max(r, g, b) - min(r, g, b)


def at_L(colour, target):
    """*colour* moved to CIE lightness *target*, keeping as much of its hue as it can.

    This is the whole emphasis mechanism. A figure that marks its point with a hue picks
    whatever lightness that hue happens to have, and the Okabe-Ito blue happens to sit at
    L* 46, which is LIGHTER than the text it has to outrank. Asking for a lightness and
    solving for the colour puts the decision the right way round: the panel states the
    weight it needs and the hue is whatever survives.

    Too dark for the target walks toward white; too light walks toward the text colour.
    Both endpoints come from agstyle, and the bisection is deterministic.
    """
    here = lstar(colour)
    anchor = "#FFFFFF" if here < target else STRUCT["text"]
    # L* is monotone in t, but which way depends on the anchor, so the bisection reads
    # the direction off the endpoint rather than assuming one.
    down = lstar(mix(colour, anchor, 1.0)) < here
    lo, hi = 0.0, 1.0
    for _ in range(48):
        t = (lo + hi) / 2
        if (lstar(mix(colour, anchor, t)) > target) == down:
            lo = t                      # not enough anchor yet
        else:
            hi = t
    out = mix(colour, anchor, (lo + hi) / 2)
    assert abs(lstar(out) - target) < 0.3, \
        f"{colour} cannot reach L* {target}; it stops at {lstar(out):.1f}"
    return out


def ms_for_n(n, n_ref, ms_ref):
    """Marker diameter, in points, whose AREA is *n* on the scale *ms_ref* sets for *n_ref*.

    A dot encodes a count by its area, not by its diameter: the eye compares the ink, and
    a diameter that runs with n exaggerates the biggest dot by the square.

    ONE PANEL CALLS THIS, panel b, on one reference. Panel c used to call it on its own,
    and the page then carried two dot-area scales: panel c drew 41 marks at 0.93 mm while
    panel b drew 102 of the same marks at 0.76 mm, so the subset printed half again the
    area of the set that contains it, and a reader carrying panel c's key up to panel b
    read L's 357 marks as about 97. Panel c draws one size now.
    """
    return ms_ref * math.sqrt(n / n_ref)


def signed(v, places=2):
    """A signed number set with a real minus sign, not a hyphen.

    The figure's headers and tick labels carry U+2212; a column of hyphens beside them
    reads as a different glyph at 6 pt, which it is.
    """
    return f"{v:+.{places}f}".replace("-", "−")


# ---------------------------------------------------------------------------
# Emphasis.  ONE tone, derived from the accent, dark enough to outrank the page.
# It marks the extreme each title names, in a, in b and in c. Nothing else takes it.
# ---------------------------------------------------------------------------

#: The thing every panel argues for. ACCENT at the lightness the argument needs: darker
#: than the grey numbers it sits beside (L* 47) and far darker than the quiet bars and
#: the context dots it has to beat (L* 70 and L* 50).
NAVY_L = 30.0
NAVY = at_L(ACCENT, NAVY_L)

#: Panel a's quiet bar, and the context dots in panels b and c. All three are context, so
#: all three give way: the bar is a tint of the text colour and the dots take the named
#: structural grey.
QUIET_BAR = tint(STRUCT["text"], 0.62)
CTX_DOT = STRUCT["muted"]

#: PANEL E'S CONNECTOR IS NOT A BAR. It joins one design's two readings, and a quantity
#: with two formulae has no interval between them, so the mark that draws it may not be the
#: mark a reader has been taught to read as one. Drawn at panel a's own bar — the same
#: `QUIET_BAR`, the same 1.37 mm height, the same round cap — with a dark dot on one end
#: and a pale dot on the other, every row of panel e printed the universal estimate-and-
#: interval glyph, and panel a keys that glyph 100 mm above as "human → simulated". A
#: reader without the caption read "random_seed_42: log-gap 1.40 to 1.72" as a range.
#: The connector is a hairline now: 0.45 mm against the bar's 1.37, butt caps against the
#: bar's round ones, and a tone 15 points of L* off panel a's bar so the two cannot be the
#: same mark seen twice. `panel_e` asserts the separation and the key names the line.
E_LINK = tint(STRUCT["text"], 0.45)
#: The connector's width, in millimetres of printed line. It is a LEADER, so it is a
#: sixth of the dot it joins and an eighth of panel a's bar: at 0.45 mm the line printed
#: a third of the dot's diameter in a tone within 6 points of L* of the pale dot's, and the
#: pale end read as the line's own cap rather than as the row's second mark. 0.2 mm ties
#: the two marks together and carries no area a reader can measure.
E_LINK_MM = 0.20

#: Minimum CIE lightness separation between a mark the panel argues for and the marks it
#: has to beat. Below about 15 the two tones are one tone on a greyscale print.
EMPH_L_MIN = 15.0


def check_emphasis():
    """Every emphasis on the page must survive the colour being thrown away."""
    for name, quiet in [("panel a bar", QUIET_BAR), ("panel a number", GREY["text"]),
                        ("panels b and c dot", CTX_DOT)]:
        d = lstar(quiet) - lstar(NAVY)
        assert d >= EMPH_L_MIN, \
            f"{name}: the emphasised mark is only {d:.1f} points of L* darker than the " \
            f"quiet one, under the {EMPH_L_MIN:.0f} a greyscale print needs"
    # The emphasis must be DARKER, never lighter. This is the fault the blue had.
    assert lstar(NAVY) < lstar(GREY["text"]), "the emphasis is lighter than the grey it beats"


# ---------------------------------------------------------------------------
# Geometry.  Absolute inches from the figure's top-left corner (R1).
# Every row of the page is a named constant and the height is their sum.
# ---------------------------------------------------------------------------

W = width_in("full")                 # 6.693 in
#: The panel letters are the leftmost ink on the page, so the left margin is a margin and
#: nothing else. THE TWO MARGINS ARE EQUAL. At 0.10 in the right one was 2.5 mm against
#: the left's 4.6, and panel d's "170" tick label reached inside 1.8 mm of the trim. The
#: 0.08 in came out of panel a's ruler, which had 1.06 in for a 0.5 range and now has 1.00.
M_L, M_R = 0.18, 0.18

#: Panels a and c share NEITHER a ruler nor a rectangle. They stack in one page column and
#: both plot a pass rate, so a shared right edge and a shared 1.00 tick invited a reader to
#: carry one ruler down the column while the scales differed by 1.62. Panel a keeps its
#: 0.50 to 1.00 on three ticks; panel c runs 0.58 to 1.00 on five, opens where its tier
#: names end, and ends on the LEFT BLOCK's right edge, 0.58 in right of panel a's plot.
#: Panel b plots a distance from the pooled rate on +/-0.06 and is its own width.
#:
#: PANEL A'S PLOT PAYS FOR ITS OWN GUTTERS. At 1.00 in the plot opened 1.07 mm right of the
#: human-n column and the column stood 1.69 mm right of VER-1's label, which is under two
#: word spaces at 6 pt: the row read "Checked as widely as claimed 165" and the numbers sat
#: inside the plot's visual field. The left block cannot grow — the right block has 1.1 mm
#: of slack — so the width came out of the ruler. The floor is BIO-3: at +0.0385 its bar
#: shows `|gap| x per_rate_mm - dot/2` mm past its dot, and under 0.835 in of plot that
#: falls below `BAR_VIS_MIN_MM` and the row turns into a ring. 0.895 in leaves 1.12 mm.
A_PLOT_W = 0.895
B_PLOT_W = 1.30

LET_DY = 0.12                        # panel letter, top of glyph
TITLE_DY = 0.24                      # panel title, top of line
KEY_DY = 0.490                       # the frameless key, centre of line
HEAD1_DY = 0.605                     # column header, upper line, centre
HEAD2_DY = 0.710                     # column header, lower line, centre; sits on the
                                     # column it names in every panel
PLOT_DY = 0.785                      # top of the plotting rectangle
#: 15 rows at 1.52 in gave a 0.095 in pitch, that is 6.9 pt of leading on 6 pt type, and
#: descenders ran into the caps below. 1.80 in gives 0.1125 in, 8.1 pt of leading. All
#: four plots take it, so both rows of the page share a baseline.
ROWS_H = 1.80
AXLAB_DY = 0.250                     # axis label centre, below the plot's bottom

#: Panels b AND c carry no key, so at the shared offsets each opened with an 8.3 mm band
#: of nothing between its title and its header, while a and d filled the same band with a
#: key. Both headers and both plots move UP into the band and both plots keep the shared
#: bottom edge, so b and c grow by what the band held instead of the page carrying two
#: holes. Their strips get the height, not the margin.
#: Each carries ONE header line, so only the lower offset moves up with them.
#:
#: THE HEADER STRIP LANDS ON THE KEY'S OWN BASELINE. Moved up by a typed 0.240 it sat at
#: 0.470 against the key's 0.490, so in page row 1 panel a's key line and panel b's header
#: line — two strips of 6 pt grey that span the gutter and read as one band across the
#: page — were 0.5 mm out of line, and page row 2 repeated it to 0.49 mm. The offset is
#: derived from `KEY_DY` now, and the plot keeps the same white under the strip that panel
#: a's plot keeps under its own headers, so the two columns of the page share one grid.
NK_HEAD2_DY = KEY_DY                                        # 0.490, panel a's key line
NK_PLOT_DY = NK_HEAD2_DY + (PLOT_DY - HEAD2_DY)             # 0.565
NK_ROWS_H = ROWS_H + (PLOT_DY - NK_PLOT_DY)                 # 2.02, same bottom as a and d
assert abs(NK_HEAD2_DY - KEY_DY) < 1e-9, \
    "the keyless panels' header strip has left the key's baseline; the two page columns " \
    "no longer line up"

#: Panel a prints one line under its contaminated column, below that column's total: the
#: words that say panel a's bars include the contaminated marks. The line sits 0.035 in
#: under panel a's axis label and to its right, so the two are nearly on one baseline and
#: the only thing holding them apart is white: `panel_a` asserts the clearance EDGE TO
#: EDGE. Measured between column origins it read 0.25 in while the glyphs were 1.78 mm
#: apart, four word spaces at this size, and the eye joined "pass rate, human and
#: simulated" to "included in the bars" across the step. The note is four words shorter
#: for the same reason: the sentence it carried is set out in full under panel c, where
#: there is width for it.
A_NOTE_DY = AXLAB_DY + 0.035

#: THE PAGE DEFINES ITS OWN RATE, once, under the panel that plots it twice. "pass rate"
#: labels three axes and "judged" heads a column, and nothing on the page said that judged
#: is yes plus no: the only route to the rule was to match panel a's 113 for BIO-5 against
#: panel d's 113 a hundred millimetres away and infer it from panel d's five-category key.
#: The line sits a leading under panel a's own axis label, centred on the same plot, so it
#: reads as that label's second line and not as a page footer.
A_NOTE2_DY = A_NOTE_DY + 0.110

#: THE CONTAMINATION STATEMENT SITS UNDER PANEL A, because panel a is the only panel on
#: the page that draws a contaminated mark. It sat under panel c, 1.0 mm below panel c's
#: own axis label and 88.6 mm below the column it describes, while panel d's note sat on
#: the same baseline and did belong to panel d: the page taught that a note under a panel
#: is that panel's and then broke the rule, so 120 contaminated cells read as 120 of panel
#: c's human cells. It is a third line under panel a now, on panel a's own note leading,
#: and it says which population each panel draws. What the word MEANS — a rubric hint
#: named the run — is a definition, and definitions belong in the caption; `main` prints
#: it, with the 12 run-item pairs x 10 personas the composition needs.
A_NOTE3_DY = A_NOTE2_DY + 0.110

ROW1_Y = 0.00
#: THE GAP IS MEASURED FROM THE LAST INK IN THE ROW ABOVE, not from the row's nominal
#: bottom. Both gaps came off one formula, `PLOT_DY + ROWS_H + AXLAB_DY + 0.16`, and landed
#: 1.3 mm apart on the page, because the lowest ink in page row 1 is panel a's contamination
#: note (0.035 in below the axis labels) and the lowest ink in page row 2 is an axis label.
#: Each row states where its own ink stops and both rows then open the same distance under
#: it; `assert` below checks the two are equal rather than trusting the arithmetic.
#:
#: ROW 2 CARRIES NO NOTE LINE AT ALL now. It carried two, panel c's contamination sentence
#: and panel d's segment floor, and both are gone: the floor itself was deleted, and the
#: contamination statement moved under the panel whose marks it describes. Row 2's last
#: ink is an axis label, which is 0.125 in higher than a note line, and the page is that
#: much shorter.
ROW1_LAST = PLOT_DY + ROWS_H + A_NOTE3_DY       # the contamination line, row 1's last
ROW2_LAST = PLOT_DY + ROWS_H + AXLAB_DY         # panel c's and panel d's axis labels
#: White between the last ink of one page row and the panel letter of the next.
ROW_GAP = 0.125
ROW2_Y = ROW1_Y + ROW1_LAST + ROW_GAP                       # 2.995
ROW3_Y = ROW2_Y + ROW2_LAST + ROW_GAP                       # 5.955
assert abs((ROW2_Y - ROW1_Y - ROW1_LAST) - (ROW3_Y - ROW2_Y - ROW2_LAST)) < 1e-9, \
    "the two page-row gaps are no longer equal ink to ink"
assert abs((NK_PLOT_DY + NK_ROWS_H) - (PLOT_DY + ROWS_H)) < 1e-9, \
    "the keyless panels no longer share a bottom edge with the keyed ones"

# --- columns, left block (panels a and c) ---------------------------------
COL_L_X = M_L
#: DEC-7 is the widest item code at 0.240 in and VER-1's rubric label, "Checked as widely
#: as claimed", the widest label at 1.098 in. Both columns are those measurements plus
#: their gutters, not guesses, and `panel_a` asserts both on every build: set by eye, the
#: code column was 0.235 in and eleven of the fifteen rows printed "DEC-1Adjusted after a
#: failure" with the code welded to the label.
A_FLAG, A_CODE, A_SHORT = 0.00, 0.090, 0.375
A_PLOT = 1.815
#: The human judged n, right-aligned against the plot's left spine. Panel a draws a
#: DIFFERENCE between two rates and used to print the n of one of them, so +0.37 on BIO-5
#: was 0.929 on 88 simulated marks minus 0.559 on 113 human ones and the page gave the 88
#: only. Panel d prints the same human n, 130 mm away and in a different row order, which
#: is not a number a reader can pair with this row.
#:
#: IT IS A COLUMN, so it needs a gutter on BOTH sides and the two are equal. At 0.04 in off
#: the spine the column cleared the plot by 1.07 mm and its own label column by 1.69 mm, so
#: the widest label and its number read as one string and the numbers sat inside the plot's
#: field. The room between VER-1's label and the spine is 8.70 mm, the numbers take 3.30,
#: and the rest is split in two: 2.70 mm each side, which is four word spaces at 6 pt.
#: `panel_a` asserts both gutters, not just the one against the plot.
A_HUMN_R = A_PLOT - 0.106
#: DEC-1's simulated end sits on 1.00, that is, ON the plot's right edge, so the gap
#: column has to clear the bar's cap as well as the spine. 0.30 in holds the widest signed
#: number (0.208 in) and still leaves 0.09 in of air at the cap.
A_GAP_R = A_PLOT + A_PLOT_W + 0.30                 # right edge of the gap column
#: The contaminated column is as wide as its own header's widest line plus a gutter.
#: "of simulated n" measures 0.524 in at 6 pt and `panel_a` asserts the column against it.
A_CON_R = A_GAP_R + 0.58
COL_L_W = A_CON_R

# --- columns, right block (panels b and d) --------------------------------
#: The gutter between the two blocks. At 0.14 in it was the tightest separation on the
#: page and the only thing holding two independent panels apart, and because the two
#: blocks run different row pitches (0.12 in against 0.20 in) their baselines interleaved:
#: panel a's "9 of 216" sat level with panel b's "L  lineage" and the eye read the two as
#: one line. 0.28 in is 7.1 mm, twice what it was, and the width came half from panel a's
#: ruler and half from panel b's, so neither block paid for it alone.
GUTTER = 0.28
COL_R_X = COL_L_X + COL_L_W + GUTTER
COL_R_W = W - M_R - COL_R_X
B_LET, B_NAME, B_TASK_R = 0.00, 0.10, 0.84
B_PLOT = 0.92
#: The rightmost ink in the right block: panels b and d both right-align an n column here.
#: The block's width is checked against THIS rather than against a typed floor, so the
#: check moves when the column does. It came in 0.05 in when the right margin went out to
#: match the left, and panel b's plot came in with it so the n column keeps its gutter.
B_JUDG_R = 2.40
assert COL_R_W > B_JUDG_R + 0.02, \
    f"the left block has eaten the right one: {COL_R_W:.3f} in for a block whose last " \
    f"column ends at {B_JUDG_R:.2f}"
#: Panel d's n column moved from the far right to the left gutter so that d's bar can
#: START where b's plot starts. The two right-column plots now share a left edge, which
#: is what the ragged corners cost: before, b opened at 0.92 and d at 0.40.
D_FLAG, D_CODE, D_N_R = 0.00, 0.105, 0.84
D_BAR = B_PLOT
D_BAR_W = B_JUDG_R - D_BAR                       # 1.60

# --- panel c: the left BLOCK's right edge, its own left edge, its own ruler --
#: Panel c's letters and names sit in panel a's two label columns, so the left block reads
#: as one table. The plot opens a gutter right of the widest tier name; `panel_c` measures
#: that name and asserts the result is wider than panel a's plot, because the whole point
#: of the move is the width it buys.
#:
#: The right edge is the LEFT BLOCK's, not panel a's plot's. Ended on panel a's plot the
#: two 1.00 ticks fell on one vertical at scales 1.62 apart, and panel c's ink stopped
#: 28.2 mm short of the block, which left the largest block of white on the page sitting
#: under panel a's right half and made the two page gutters 7.1 and 28.2 mm.
#: THE BLOCK'S EDGE IS WHERE THE LAST TICK LABEL ENDS, not where the plot's spine does.
#: A tick label is centred on its tick, so a plot ruled out to `C_RIGHT` hung its "1.0"
#: 1.4 mm past the block and the page's two gutters came out 7.12 mm in row 1 and 5.84 mm
#: in row 2. `panel_c` pulls the spine in by half that label and asserts the label's right
#: edge lands on `C_RIGHT`, so both page rows gutter at 7.1 mm.
C_RIGHT = A_CON_R
C_GUTTER = 0.12

RATE_LO, RATE_HI = 0.50, 1.00        # panel a's ruler
RATE_TICKS = [0.50, 0.75, 1.00]
RATE_TICK_LABELS = ["0.5", "0.75", "1.0"]

#: Panel c's own ruler. The lowest trace is 0.610, so 0.56 gives it a clear margin off the
#: spine, and five ticks at a 0.1 pitch cannot be mistaken for panel a's three at 0.25.
#:
#: THE LOW END AND THE GUTTER ARE SET TOGETHER, by the tick-coincidence check below. At
#: 0.58 over a 0.07 in gutter, pulling the spine in by half the "1.0" label dropped panel
#: c's 0.7 tick onto panel a's 0.5 tick, 0.05 mm apart on one vertical, which is the false
#: rhyme the separate ruler exists to stop. 0.56 over 0.12 in puts the nearest pair of
#: ticks 4.2 mm apart, the widest separation any of the tried combinations gives.
C_RATE_LO, C_RATE_HI = 0.56, 1.00
C_RATE_TICKS = [0.6, 0.7, 0.8, 0.9, 1.0]
C_RATE_TICK_LABELS = ["0.6", "0.7", "0.8", "0.9", "1.0"]

# --- panel e: the six notochord designs, both epsilon conventions ----------
#: PANEL E ENDS ON THE PAGE'S RIGHT MARGIN, like both rows above it. Laid out from a typed
#: 4.33 in value column, its rightmost ink stopped 27.2 mm short of the trim against 4.5 mm
#: for the row above, so the page's right edge stepped in by 21 mm at the last row. The
#: column positions are DERIVED INSTEAD, right to left, from the one string that has to
#: land on the margin: the note beside the brace. `panel_e` measures that note and solves
#: for the rest, so the plot takes whatever width is left over.
#: The design names are RIGHT-ALIGNED, on this gutter back from the plot's left spine.
#: Left-aligned on the margin they ran ragged into the widest band of white on the page:
#: the top three ended at 23.4, 24.4 and 19.4 mm while their first marks opened at 67.6,
#: 67.6 and 65.3, so the row that is furthest from its label was also the one whose label
#: stopped shortest. Flush on the spine, every name ends the same distance from the ruler
#: and the ragged edge is on the margin side, where nothing has to be tracked across it.
E_NAME_GUT = 0.060
#: "random_seed_1337" is the widest design name at 0.724 in and `panel_e` asserts the
#: column against it, as panel a asserts its own two label columns.
E_PLOT = 0.90
E_BRACE_W = 0.045                                  # the byte-identical brace's arm
E_BRACE_GAP = 0.10                                 # value column to brace
E_NOTE_GAP = 0.045                                 # brace to its note
#: TWO VALUE COLUMNS, one per convention, because the panel draws two marks per row and
#: each of them has to carry a printed number. With one column the row's near-black dot
#: was unlabelled and the only number in sight belonged to the pale end, so a reader
#: holding Figure 1c's 1.404 found a black dot at 1.725 under a header naming the other
#: convention. The gap between the two columns, and the gutter from the left one back to
#: the plot, are the widths their own headers need.
E_COL_GAP = 0.07
E_HEAD_GUT = 0.10
#: THE DOTS SIT WITH THE MARKS THEY EXPLAIN, not over the numbers. Each value header used
#: to carry its column's own dot, which put the panel's whole key 11 to 80 mm right of and
#: above the marks it keyed, so the two ends of a row reached the eye before anything said
#: what they were. The key is a `key_row` now, on the header's own line, opening on the
#: plot's left spine and spaced by `KEY_PAD` and `KEY_GAP` like every other key on the
#: page; the value columns keep the two words the key defines.
E_TITLE_DY = TITLE_DY
#: ONE header line, and it sits below the title rather than beside it. Set level with the
#: title to save 2 mm, the right-aligned header read as the tail of the title's own line.
E_HEAD_DY = 0.420
E_PLOT_DY = 0.495
E_ROWS = 6
#: Six rows at panel a's 0.1125 in pitch, so every row on the page is set on one leading.
E_ROWS_H = 0.1125 * (E_ROWS + 1)
E_AXLAB_DY = AXLAB_DY

#: Panel e's ruler. Both conventions' values fall inside it: eps = 0 runs 1.373 to 1.725
#: and eps = 0.1 runs 1.116 to 1.404, and `load` asserts the axis still holds them.
#:
#: IT IS CLIPPED TO THE DATA. At 1.05 to 1.80 the six rows left 7.0 mm of plot empty at the
#: left end and 8.7 mm at the right, 18 per cent of an 86 mm rectangle carrying no mark, and
#: the empty right end sat between the last dot and the value columns that print the same
#: numbers. 1.09 to 1.76 keeps a dot's own radius of air outside the extremes and nothing
#: else; `notochord_designs` asserts both ends against the data.
#:
#: Panel e NAMES THE TWO CONVENTIONS BY THEIR FORMULAE, not by an epsilon. Figure 1c spells
#: its own axis "log-gap, ln(T+0.1) - ln(B+0.1)" for the same reason, so a reader carrying
#: a number between the two figures reads one notation. The second reason is mechanical:
#: Avenir Light has no U+03B5, so every epsilon on the page fell back to another typeface
#: and printed a step heavier than the words around it, six times in one panel.
GAP_LO, GAP_HI = 1.09, 1.76
#: Figure 1c's epsilon. Panel e exists because the stored artifacts carry the other one,
#: and a reader holding a file of eps = 0 numbers has to be able to find them in the paper.
EPS_FIG1C = 0.1
#: The two conventions, named once each, here.
EPS0_NAME = "ln T − ln B"
EPS1_NAME = f"ln(T + {EPS_FIG1C}) − ln(B + {EPS_FIG1C})"
#: What each value column is headed. The KEY carries the formula, beside the dot that
#: draws it, so the column only has to say which of the two it holds and the gutter between
#: the numbers and the marks stays under 3 mm. The title then states the finding instead of
#: spelling two formulae a reader had to carry 60 mm to the marks.
E_HEAD_FIG1C = "as Fig. 1c"
E_HEAD_STORED = "stored"
#: What T and B are. It was a 98 mm sentence along the page's bottom edge, the longest of
#: four such lines and the fourth of them, and the brief for this figure was labels. It is
#: a DEFINITION, like the word "contaminated", so `main` prints it for the caption, which
#: is where Figure 1c sends the same two counts.
E_TB_NOTE = ("T is the design's predicted notochord activity at 16 hpf and B the mean "
             "over the 24 background cell types")
GAP_TICKS = [1.1, 1.3, 1.5, 1.7]
GAP_TICK_LABELS = ["1.1", "1.3", "1.5", "1.7"]

#: The page ends a margin under panel e's AXIS LABEL. Nothing sits below it: the sentence
#: that spelled T and B is a definition and `main` prints it for the caption, and the
#: contamination sentence that sat there before that is now under panel a, which is the
#: only panel that draws a contaminated mark.
H = ROW3_Y + E_PLOT_DY + E_ROWS_H + E_AXLAB_DY + 0.20

#: Panel b's axis: the tier's rate MINUS the pooled rate. The widest tier is 0.0502 out,
#: so the axis keeps a little more room than the data: a dot drawn on the frame reads as
#: a dot that ran out of plot.
DEV_LO, DEV_HI = -0.06, 0.06
DEV_TICKS = [-0.05, 0.0, 0.05]
DEV_TICK_LABELS = ["−0.05", "0", "+0.05"]

#: White between the "pooled 0.854" caption's last glyph and the dashed rule it names, in
#: INCHES. Panels b and c print the same caption against the same kind of rule and each set
#: the offset in its own data units: 0.0015 of a 0.12 axis in b and 0.008 of a 0.42 axis in
#: c, which is 0.42 mm of paper in one panel and 1.3 mm in the other. One number on one
#: ruler, converted per panel, so the caption cannot land against the rule it labels.
CAP_DX_IN = 0.047

#: Panel b's dot AREA is the tier's human n, and `ms_for_n` sets the diameter. Drawn at one
#: size the nine dots said nothing about an n that spans 3.5 times, and the tier the title
#: calls out rests on the fewest of all: 2 traces and 102 marks against L's 6 and 357. The
#: least-supported dot was drawn exactly as strongly as the best-supported one in a panel
#: whose title reports that dot's 0.050 as a measurement. Figure 2's panel c encodes
#: coverage by area over a 2.6x spread, so a reader arrives already holding the mapping.
#: The navy fill carries the callout; it is a colour, which encodes no magnitude.
#:
#: THIS IS THE PAGE'S ONLY DOT-AREA SCALE. At 5.4 the smallest dot printed 2.89 pt of
#: marker, and the white edge took 0.4 of that off the fill, so tier N — the dot the title
#: names — reached the page as 0.76 mm of navy. 6.0 puts the same dot at 3.21 pt with no
#: edge to lose, and the largest at 6.0 pt inside a 14.7 pt row pitch.
TIER_MS_MAX = 6.0
#: The floor a PRINTED dot may not fall under, in points: marker size minus the edge width,
#: because an edge drawn in white is paper and not ink. The old floor was stated on the
#: marker size alone and the comment called 2.6 pt "0.92 mm", so a 2.89 pt marker with a
#: 0.4 pt white ring passed a check written to stop exactly what it printed. 3.0 pt is
#: 1.06 mm of fill.
MS_MIN_PT = 3.0

#: Panel a's bar: height in row units, and the dot that anchors it at the human rate.
BAR_H = 0.48
HUM_MS = 3.6
#: The floor on the bar a reader can SEE: its length past the dot's edge, in millimetres.
#: Measured on the whole bar from the dot's CENTRE, the floor was a floor on nothing the
#: page shows: DEC-7's +0.02 is 1.02 mm of bar and the dot that sits on one end of it is
#: 1.27 mm across, so 0.42 mm of bar reached the paper and the row printed as a bare dot,
#: which is the mark for "no difference". The old assert could not catch it either: it
#: checked a thin bar against the presence of a printed number, and every row prints one.
#: A row under this floor draws its dot as an OPEN RING and keeps its number.
BAR_VIS_MIN_MM = 1.0
#: The open ring's stroke. Heavy enough that the ring is a ring and not a grey dot.
RING_MEW = 0.7

#: Panel c draws EVERY TRACE AT ONE SIZE, in points of diameter. Area was the trace's human
#: n here as well, on panel b's rule but on panel c's own reference, and two area scales on
#: one page is one encoding with two meanings: 41 marks printed at 0.93 mm here while the
#: 102 marks of the tier containing them printed at 0.76 mm in panel b. Inside this panel
#: the channel did not resolve either — 34 traces spanning 41 to 70 marks reached the page
#: at three fill widths, 21 of the 34 identical, over 0.34 mm of diameter in all. The two
#: traces the title names print their own n beside their rate, which is the only place the
#: denominator was doing work.
TRACE_MS = 4.0
#: The white ring that separates two dots dodged into one strip. It is paper, so it comes
#: off the fill before the fill is checked against `MS_MIN_PT`.
TRACE_MEW = 0.5
#: Two traces of one tier may land within a dot of each other (L2 and L4 are 0.002 apart).
#: The second one steps off the strip's centre line by one dot, up then down, until it is
#: clear. Deterministic, so a rebuild is pixel-identical; no jitter and no seed.
DODGE_STEP = 0.95
DODGE_LADDER = (0, 1, -1, 2, -2, 3, -3)

#: PANEL C NO LONGER DRAWS A TIER RATE. It hung a triangle over each strip with its tip on
#: the tier's own rate, and the nine tips were the nine numbers panel b already plots: every
#: triangle equalled pooled plus panel b's dot to 0.001, on nine of nine tiers. Two marks
#: for one quantity is a duplication, and this one was also a MISREADING: a mark centred
#: over a strip of dots reads as the centre of those dots, and a tier rate is pooled over
#: the tier's marks, not averaged over its traces. The two agree to 0.003 on eight tiers
#: and disagree by 0.032 on N — the tier panel b's title calls out — because N's two traces
#: carry 41 and 61 marks. The tier rate is drawn once now, in panel b, whose axis runs
#: 275 mm per unit against panel c's 110, whose dots clear the zero rule by their own
#: radius, and whose axis label says the rate is taken over the tier's marks. Panel c draws
#: 34 traces and panel b nine tiers; the two panels run the same nine rows in the same
#: order, which is the tie between them, and panel c's header names it.

#: Marks the five values a reviewer could leave, in the order they stack. The order is
#: the LIGHTNESS order: judged first, then the three kinds of non-judgement, palest last.
#: Running the stack monotonically is what lets a reader read a bar from left to right as
#: a ramp, and it moved the one-mark 'n/a item' sliver off the 170 end of the axis.
#:
#: Blue is the accent in a, b and c, so nothing here may take it. `check_mark_colours`
#: asserts an even lightness ladder across the five and a chroma ceiling under the accent.
MARK_KEY = ["yes", "no", "abstain", "n/a item", "n/a agent"]
MARK_L = {"yes": 20.0, "no": 36.0, "abstain": 52.0, "n/a item": 67.0, "n/a agent": 82.0}
MARK_BASE = {
    "yes": STRUCT["text"],
    "no": mix(STRUCT["muted"], STRUCT["text"], 0.20),
    # Desaturated toward grey, not toward white. Raw Okabe-Ito purple was the loudest mark
    # on the page, louder than the blue that carries the argument.
    "abstain": mix(WONG["purple"], GREY["mid"], 0.55),
    "n/a item": mix(WONG["amber"], GREY["mid"], 0.30),
    "n/a agent": mix(WONG["amber"], GREY["mid"], 0.30),
}
MARK_COLOUR = {k: at_L(MARK_BASE[k], MARK_L[k]) for k in MARK_KEY}
MARK_FIELD = {"yes": "yes", "no": "no", "n/a item": "na_item",
              "n/a agent": "na_agent", "abstain": "abstain"}
MARK_L_STEP = 14.5

#: ONE SPACING RULE FOR EVERY KEY ON THE PAGE: white from a glyph to its own label, and
#: white between one entry and the next. A key groups by proximity and by nothing else, so
#: the second number has to be the larger one. Panel a ran 1.4 mm against 1.65 mm nominal,
#: which measured 2.21 mm and 1.10 mm once the wedge's empty advance and the dot's overhang
#: were counted, and the word "gated" ended up twice as close to the next entry's glyph as
#: to the wedge it names. Panel d, on the same page, ran 0.86 against 1.78 and grouped
#: correctly. These are panel d's numbers, and both keys take them.
KEY_PAD = 0.034                      # 0.86 mm, glyph to its own label
KEY_GAP = 0.098                      # 2.49 mm, entry to entry

#: A gated item's wedge. Quiet grey: it carries structure, not the argument (R5).
GATE_COL = STRUCT["faint"]
#: Half-height of the wedge, in inches. At 0.052 the glyph was 2.64 mm tall in a 2.86 mm
#: row pitch, so panel d's six gated rows left 0.17 to 0.25 mm of white between them and
#: printed as one serrated ribbon rather than as six row marks. 0.034 leaves 1.13 mm.
GATE_S = 0.034

#: PANEL D HAS NO WIDTH FLOOR. It floored a non-zero segment at 3 marks and took the
#: excess off the row's yes block, so that a one-mark sliver printed at 0.66 mm instead of
#: 0.22. That inflates every segment under 3 marks and makes the 0 / 85 / 170 axis a false
#: ruler for the dark block a reader actually measures: BIO-1 drew yes plus no as 163.9
#: marks while the column 12 mm to its left printed 168, and seven of the fifteen rows
#: carried the error (BIO-1 4.1 marks, BIO-3 3.1, BIO-2 2.2, DEC-7 2.1, VER-1 1.9, DEC-5
#: 1.0, DEC-6 0.1). The note under the axis named the rule and not its size, so the one
#: panel that exists to make coverage checkable could not itself be checked. One mark is
#: 0.221 mm of bar and prints as a hairline, which is what one mark in 170 looks like.

#: One typographic normalisation, owned by `fig2data` so every panel draws one string per
#: code. These two names are shims, so this file's one call site keeps its assert.
SHORT_FIX = F.SHORT_FIX
normalise_short = F.normalise_short


def check_mark_colours():
    """Panel d's stack must separate in greyscale, and the comment must not drift."""
    for a, b in zip(MARK_KEY, MARK_KEY[1:]):
        d = lstar(MARK_COLOUR[b]) - lstar(MARK_COLOUR[a])
        assert d >= MARK_L_STEP, \
            f"{a} and {b} are {d:.1f} points of L* apart, under the {MARK_L_STEP:.0f} " \
            "the stack needs to survive greyscale"
    # Nothing in d may shout louder than the accent that carries a, b and c.
    for k in MARK_KEY:
        assert chroma(MARK_COLOUR[k]) < chroma(ACCENT), \
            f"{k} is more saturated than the figure's accent"


# ---------------------------------------------------------------------------
# Data.  Every number is loaded, and every relation between two sources checked.
# ---------------------------------------------------------------------------

#: Panel e's two files. The ranked table is the artifact the project's stored notochord
#: results are keyed to, and the FASTA is the only thing that can prove the duplicate pair
#: is a duplicate: the two rows differ in T at the fourth decimal, which is oracle noise on
#: one molecule, and a table cannot tell that from two molecules that happen to score alike.
NOTO_RANKED = F.CRE / "analysis/scaffold-campaigns/sequences/notochord_ranked.csv"
NOTO_FASTA = F.CRE / "analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta"

#: The six values this panel was added to publish, as the author gave them, at the three
#: decimals the panel prints. `notochord_designs` recomputes each one from the stored T and
#: B and asserts the printed string against this, so a silent change to either file fails
#: the build rather than quietly reprinting a different number under the same caption.
EPS0_PRINTED = {
    "random_seed_42": "1.725", "random_seed_777": "1.725", "C02_noto_v2": "1.716",
    "C03_foxa2": "1.559", "C01_tbxta": "1.542", "random_seed_1337": "1.373",
}


def _is_contaminated(row):
    return str(row.get("contaminated", "")).lower() in ("true", "1", "yes")


def design_name(code):
    """The stored id with its two housekeeping prefixes off, and nothing else changed.

    Panel e is a traceability panel, so a row has to carry the string a reader can grep in
    the artifacts. `ISM_` says the optimiser and `NOTO16_` the campaign, and both are the
    same on every row, so neither separates one row from another.
    """
    for p in ("ISM_", "NOTO16_"):
        if code.startswith(p):
            code = code[len(p):]
    return code


def read_fasta(path):
    """The sequences, by id. Plain text, one entry per `>` line."""
    seqs, name = {}, None
    for line in path.open():
        line = line.strip()
        if line.startswith(">"):
            name = line[1:].split()[0]
            seqs[name] = []
        elif name and line:
            seqs[name].append(line)
    return {k: "".join(v) for k, v in seqs.items()}


def notochord_designs():
    """The six designs at both epsilons, with the duplicate pair proved from the FASTA.

    The panel's claim is that eps is a convention and not a result: it moves every number
    and reorders no molecule. Both halves are asserted here. The stored `log_gap` column
    must be reproduced by eps = 0 and must NOT be reproduced by eps = 0.1, or the two
    conventions are two spellings of one and the panel has nothing to say.
    """
    rows = list(csv.DictReader(NOTO_RANKED.open()))
    assert len(rows) == 6, f"expected 6 notochord designs, got {len(rows)}"
    seqs = read_fasta(NOTO_FASTA)
    out = []
    for r in rows:
        t, b = float(r["target_mean"]), float(r["background_mean"])
        g0 = math.log(t / b)
        g1 = math.log((t + EPS_FIG1C) / (b + EPS_FIG1C))
        stored = float(r["log_gap"])
        assert abs(g0 - stored) < 1e-3, \
            f"{r['id']}: the stored log_gap {stored} is not ln(T/B) = {g0:.4f}"
        assert abs(g1 - stored) > 0.1, \
            f"{r['id']}: eps = {EPS_FIG1C} also reproduces the stored value; the panel " \
            "draws one convention twice"
        assert r["id"] in seqs, f"{r['id']} has no sequence in {NOTO_FASTA.name}"
        out.append(dict(id=r["id"], name=design_name(r["id"]), t=t, b=b, g0=g0, g1=g1))

    # The duplicate pair, read off the sequences rather than off the scores.
    by_seq = collections.defaultdict(list)
    for d in out:
        by_seq[seqs[d["id"]]].append(d["name"])
    dup = sorted(sorted(v) for v in by_seq.values() if len(v) > 1)
    assert len(dup) == 1 and len(dup[0]) == 2, \
        f"the six designs no longer hold exactly one duplicate pair: {dup}"
    assert len(by_seq) == 5, f"{len(by_seq)} distinct sequences among the six rows"

    # Printed to three decimals, the pair is one number, so the panel sorts the tie by id
    # rather than by a fourth decimal of oracle noise no reader can see.
    order = sorted(out, key=lambda d: (-round(d["g0"], 3), d["id"]))
    for d in order:
        assert f"{d['g0']:.3f}" == EPS0_PRINTED[d["name"]], \
            f"{d['name']} prints {d['g0']:.3f}, the panel was built to print " \
            f"{EPS0_PRINTED[d['name']]}"
    assert set(EPS0_PRINTED) == {d["name"] for d in order}, \
        "the designs in the file are not the six the panel names"

    # One molecule per sequence, then the ranking at each epsilon. They must agree: that
    # is the panel's whole statement, and the tied pair is excluded because a tie has no
    # order to preserve.
    one = [d for d in order if d["name"] != dup[0][1]]
    assert len(one) == 5, [d["name"] for d in one]
    rank0 = sorted(one, key=lambda d: -d["g0"])
    rank1 = sorted(one, key=lambda d: -d["g1"])
    assert [d["name"] for d in rank0] == [d["name"] for d in rank1], \
        f"eps reorders the designs: {[d['name'] for d in rank0]} against " \
        f"{[d['name'] for d in rank1]}"
    assert GAP_LO < min(d["g1"] for d in out) and max(d["g0"] for d in out) < GAP_HI, \
        "panel e's axis no longer holds both conventions"
    # The lead over the first distinct competitor, at each convention. The panel prints
    # neither; `main` prints both, because they are the measured reason the convention
    # could move at all and the legend quotes them.
    lead0 = rank0[0]["g0"] - rank0[1]["g0"]
    lead1 = rank0[0]["g1"] - rank0[1]["g1"]
    assert lead0 > 0 and lead1 > lead0, \
        "moving to eps = 0.1 no longer widens the lead over the first distinct competitor"
    # The number the TITLE may claim a ranking over. It is the count of distinct sequences,
    # not of rows: the panel draws six rows and its own brace says two of them are one
    # molecule, so a title over six contradicted the brace under it. Spelled, because the
    # title is a sentence.
    words = {4: "four", 5: "five", 6: "six", 7: "seven"}
    return dict(rows=order, dup=dup[0], lead0=lead0, lead1=lead1,
                runner=rank0[1]["name"], n_distinct=len(by_seq),
                n_distinct_word=words[len(by_seq)])


def simulated_contamination():
    """Per item: contaminated marks of every kind, and the subset that are judged.

    Panel a plots a JUDGED rate, so the only contamination that touches the mark it draws
    is contamination on a judged cell. Counting all contaminated marks against a judged
    denominator mixes two populations and overstates the share: BIO-5 carries 20
    contaminated marks but only 13 of them are judged, against 88 judged marks in all.
    """
    rows = list(csv.DictReader(F.SIM_MARKS.open()))
    assert len(rows) == 5100, f"expected 5,100 simulated marks, got {len(rows)}"
    allc, judc, jud = collections.Counter(), collections.Counter(), collections.Counter()
    pairs = set()
    for r in rows:
        judged = r["value"] in ("Y", "N")
        if judged:
            jud[r["item"]] += 1
        if _is_contaminated(r):
            allc[r["item"]] += 1
            pairs.add((r["run"], r["item"]))
            if judged:
                judc[r["item"]] += 1
    assert sum(allc.values()) == 120, "expected 120 contaminated cells"
    # The footer names the composition, so the composition is read off the file.
    assert len(pairs) == 12, f"the 120 contaminated marks span {len(pairs)} run-item pairs"
    personas = sum(allc.values()) // len(pairs)
    assert personas == 10, f"{personas} personas per contaminated run-item pair, expected 10"
    assert sum(judc.values()) < sum(allc.values()), \
        "every contaminated mark is now judged; the two columns have collapsed"
    return dict(n_marks=len(rows), all=allc, judged=judc, judged_n=jud,
                pair_set=pairs, pairs=len(pairs), personas=personas,
                total_all=sum(allc.values()), total_judged=sum(judc.values()),
                total_judged_n=sum(jud.values()))


def simulated_clean():
    """Per item, the simulated pass rate with the contaminated marks dropped.

    `fig2data.simulated_items()` includes them, by design, because that is what the
    Methods quotes. Panel a has to let a referee separate leniency from contamination, so
    the clean half is computed here from the same raw file.
    """
    rows = list(csv.DictReader(F.SIM_MARKS.open()))
    keep = collections.defaultdict(collections.Counter)
    for r in rows:
        if not _is_contaminated(r):
            keep[r["item"]][r["value"]] += 1
    out = {}
    for code in F.ITEMS:
        c = keep[code]
        y, n = c["Y"], c["N"]
        out[code] = dict(judged=y / (y + n), n=y + n)
    assert sum(v["n"] for v in out.values()) < 5100, "nothing was dropped"
    return out


def load():
    """Load the four panels' numbers and assert what the Methods already states."""
    check_emphasis()
    check_mark_colours()
    stats = F.load_stats()
    hum = F.human_items(stats)
    sim = F.simulated_items()
    cln = simulated_clean()
    con = simulated_contamination()
    short = normalise_short(F.load_rubric_short())
    assert short["BIO-7"].endswith("cell type") and short["BIO-1"].startswith("Cell type"), \
        f"panel a's column spells one noun two ways: {short['BIO-1']!r}, {short['BIO-7']!r}"

    # -- panel a ---------------------------------------------------------
    gap = {c: sim[c]["judged"] - hum[c]["judged"] for c in F.ITEMS}
    gap_clean = {c: cln[c]["judged"] - hum[c]["judged"] for c in F.ITEMS}
    a_order = sorted(F.ITEMS, key=lambda c: -gap[c])
    lenient = set(stats["vs_simulated"]["largest_gap_items"])
    assert set(a_order[:3]) == lenient, f"{a_order[:3]} != {sorted(lenient)}"
    # Panel a's title names the two ends of the three lenient gaps, and the gap column
    # prints both, so the claim is read off the page rather than trusted.
    lo_gap = min(gap[c] for c in lenient)
    hi_gap = max(gap[c] for c in lenient)
    assert (round(lo_gap, 2), round(hi_gap, 2)) == (0.34, 0.37), \
        f"panel a's title names 0.34 to 0.37; the data say {lo_gap:.3f} to {hi_gap:.3f}"
    assert max(abs(gap[c]) for c in F.ITEMS if c not in lenient) < lo_gap, \
        "an item outside the three now moves as far as the three"
    for c in F.ITEMS:                       # the raw marks must reproduce stats.json
        assert abs(gap[c] - stats["vs_simulated"]["gap_sim_minus_human"][c]) < 5e-4, c
    # The panel's claim survives dropping every contaminated mark. This is the finding
    # the contaminated column exists to let a reader check.
    assert set(sorted(F.ITEMS, key=lambda c: -gap_clean[c])[:3]) == lenient, \
        "the three lenient items change once the contaminated marks are dropped"
    assert all(gap_clean[c] > 0.30 for c in lenient), "a clean gap fell below 0.30"
    shift = max(abs(cln[c]["judged"] - sim[c]["judged"]) for c in F.ITEMS)
    assert shift < 0.02, f"dropping contaminated marks now moves a rate by {shift:.3f}"
    # The contaminated column's numerator and denominator must come from ONE population,
    # and the denominators must be the judged n that panel a's bars rest on.
    for c in F.ITEMS:
        assert con["judged"][c] <= con["all"][c], c
        assert con["judged_n"][c] == sim[c]["n"], \
            f"{c}: judged n is {con['judged_n'][c]} here and {sim[c]['n']} in fig2data"
    assert con["total_judged_n"] == sum(sim[c]["n"] for c in F.ITEMS) == 3814, \
        f"the simulated judged n is {con['total_judged_n']}, expected 3,814"
    assert con["judged"]["BIO-5"] == 13 and con["all"]["BIO-5"] == 20, \
        "BIO-5 no longer splits 13 judged of 20 contaminated"
    # The two panels print different denominators for the same item under different
    # headers, which is only safe while each header names its own population.
    assert sim["BIO-6"]["n"] != hum["BIO-6"]["n"], \
        "the simulated and human n have converged; a's and d's headers no longer differ"

    # -- panels b and c, from the raw human marks ------------------------
    rows = list(csv.DictReader(F.HUM_MARKS.open()))
    assert len(rows) == 2550, f"expected 2,550 human marks, got {len(rows)}"
    by_tier = collections.defaultdict(collections.Counter)
    runs_here = collections.defaultdict(set)
    for r in rows:
        t = F._tier("0" if r["run"].startswith("P") else r["run"][0])
        by_tier[t][r["value"]] += 1
        runs_here[t].add(r["run"])
    tiers = {}
    for t, c in by_tier.items():
        y, n = c["Y"], c["N"]
        tiers[t] = dict(rate=y / (y + n), judged=y + n, n_traces=len(runs_here[t]))
    assert sum(v["n_traces"] for v in tiers.values()) == 34
    assert sum(v["judged"] for v in tiers.values()) == 1988

    # WHAT THE HUMAN FILE DOES NOT SAY. The contamination flag is a column of the
    # SIMULATED marks and the human file has no such column, which is what lets panels b,
    # c and d say "human marks only". It is not the same as saying the hint did not reach
    # them: the twelve hinted run-item pairs are in the human panel too, and the project's
    # own README says the hint contaminates a human mark exactly as it contaminated a
    # simulated one. The figure cannot carry that in the width it has; `main` prints it
    # for the legend, measured here rather than asserted away.
    assert "contaminated" not in rows[0], \
        "the human marks now carry a contamination flag; panels b, c and d must use it"
    n_rev_h = len(rows) // (sum(v["n_traces"] for v in tiers.values()) * len(F.ITEMS))
    hum_hinted = [r for r in rows if (r["run"], r["item"]) in con["pair_set"]]
    hum_hinted_judged = sum(1 for r in hum_hinted if r["value"] in ("Y", "N"))
    assert len(hum_hinted) == con["pairs"] * n_rev_h, \
        f"{len(hum_hinted)} human marks on the {con['pairs']} hinted pairs, expected " \
        f"{con['pairs'] * n_rev_h}"

    # the same quantity from stats.json, which stores Z split in two
    stored = stats["performance"]["tiers"]
    for key, t in [("0", "P"), ("C", "C"), ("F", "F"), ("L", "L"), ("N", "N"),
                   ("S", "S"), ("T", "T"), ("X", "X")]:
        assert abs(stored[key]["judged"] - tiers[t]["rate"]) < 1e-9, \
            f"tier {t}: marks say {tiers[t]['rate']}, stats.json says {stored[key]['judged']}"
    assert "Z" in tiers and {"Z-objective", "Z-oracle"} <= set(stored), \
        "Z is no longer the collapsed tier"

    runs = stats["performance"]["runs"]
    assert len(runs) == 34
    pooled = sum(v["judged"] * v["judged_n"] for v in runs.values()) \
        / sum(v["judged_n"] for v in runs.values())
    assert abs(pooled - 0.854) < 5e-4, f"per-trace values pool to {pooled:.4f}"

    # Panel b's title names ONE number, the widest tier's distance from pooled, and that
    # tier prints the same number beside its own dot. There is no band: the earlier build
    # shaded +/- ceil(dev) and then checked the dots fell inside it, which is a check that
    # cannot fail. What is asserted here is only that the axis still holds the data and
    # that the printed number still rounds the way the title spells it.
    dev = {t: v["rate"] - pooled for t, v in tiers.items()}
    widest = max(dev, key=lambda t: abs(dev[t]))
    assert widest == "N", f"the widest tier is now {widest}, not N"
    assert round(abs(dev[widest]), 3) == 0.050, \
        f"panel b's title says 0.050; the widest tier is {abs(dev[widest]):.4f} out"
    assert dev[widest] < 0, "the widest tier is now ABOVE pooled; the title says below"
    assert abs(dev[widest]) < DEV_HI, \
        f"tier {widest} sits {dev[widest]:.3f} from pooled, outside the +/-{DEV_HI} axis"
    runner = sorted(tiers, key=lambda t: -abs(dev[t]))[1]
    assert abs(dev[runner]) < abs(dev[widest]) - 0.005, \
        "two tiers are now equally wide; one navy dot can no longer mark the widest"

    # stats.json stores the RAW tier ("0" for plain, "Z-objective"/"Z-oracle" for Z), so
    # it goes through the same collapse the tier table used. Without it three traces fall
    # out of their block and panel c draws 31 of 34.
    # (rate, tier, judged n). The n is panel c's denominator, which the panel drew without:
    # it is what makes a tier's pooled rate differ from the mean of its traces' rates, and
    # tier N is both the tier panel b calls out and the one where the two disagree most.
    traces = {k: (v["judged"], F._tier(str(v["tier"])), v["judged_n"])
              for k, v in runs.items()}
    assert set(t for _, t, _ in traces.values()) == set(tiers), \
        "panel c's tiers and panel b's tiers are no longer the same nine"
    for t in tiers:
        ks = [k for k in traces if traces[k][1] == t]
        n_sum = sum(traces[k][2] for k in ks)
        assert n_sum == tiers[t]["judged"], \
            f"tier {t}: its traces carry {n_sum} marks, panel b prints {tiers[t]['judged']}"
        pooled_t = sum(traces[k][0] * traces[k][2] for k in ks) / n_sum
        assert abs(pooled_t - tiers[t]["rate"]) < 5e-4, \
            f"tier {t}: its traces pool to {pooled_t:.4f}, panel b plots {tiers[t]['rate']:.4f}"
    # The reconciliation panel c exists to make possible, stated as a number `main` prints:
    # the tier where the mean of the traces is furthest from the rate panel b draws.
    spread = max(tiers,
                 key=lambda t: abs(tiers[t]["rate"]
                                   - sum(traces[k][0] for k in traces if traces[k][1] == t)
                                   / tiers[t]["n_traces"]))
    low = sorted(traces, key=lambda k: traces[k][0])[:2]
    assert low == ["N2", "L5"], f"the two lowest traces moved: {low}"
    assert traces[low[0]][1] != traces[low[1]][1], \
        "the two lowest traces are now in one tier; panel c's title says they are not"
    third = sorted(traces, key=lambda k: traces[k][0])[2]
    assert pooled - traces[low[1]][0] > 0.20 > pooled - traces[third][0], \
        "panel c's title says exactly two traces sit more than 0.2 below pooled"
    assert C_RATE_LO < min(v for v, _, _ in traces.values()), \
        f"panel c's ruler no longer holds every trace: {min(traces.values())}"
    assert max(v for v, _, _ in traces.values()) <= C_RATE_HI, "a trace sits above panel c's ruler"

    # -- panel d ---------------------------------------------------------
    for c in F.ITEMS:
        d = hum[c]
        total = sum(d[MARK_FIELD[k]] for k in MARK_KEY)
        assert total == 170, f"{c} mark distribution sums to {total}, expected 170"
    # The thinnest non-zero segment on the page, in marks. `panel_d` draws it true and
    # `main` prints what it measures in millimetres, so what a hairline on this plate
    # means is on the record rather than left to the eye.
    thinnest = min((hum[c][MARK_FIELD[k]] for c in F.ITEMS for k in MARK_KEY
                    if hum[c][MARK_FIELD[k]]), default=0)
    # Sorted by human n, the title is a statement about the picture: the gated rows are
    # the bottom block. In rubric order they were at positions 4, 5, 6, 7, 8 and 11 and a
    # reader had to collect six scattered wedges to check the claim.
    d_order = sorted(F.ITEMS, key=lambda c: -hum[c]["n"])
    assert set(d_order[-len(F.GATED):]) == set(F.GATED), \
        "sorting panel d by human n no longer puts the gated items in one block"
    assert max(hum[c]["n"] for c in F.GATED) < min(hum[c]["n"] for c in F.ITEMS
                                                   if c not in F.GATED), \
        "panel d's title claims every gated item is judged on fewer marks; it is not"
    assert len(F.GATED) == 6, "the wedge key says six items are gated"

    tier_order = sorted(tiers, key=lambda t: (-tiers[t]["n_traces"], t))
    # Panel c groups its traces in panel b's row order, so a tier is the same distance
    # down both panels and a reader can carry one order across the page.
    c_groups = [(t, sorted((k for k in traces if traces[k][1] == t),
                           key=lambda k: -traces[k][0])) for t in tier_order]
    assert sum(len(ks) for _, ks in c_groups) == 34, "a trace fell out of its tier"
    for t, ks in c_groups:
        assert len(ks) == tiers[t]["n_traces"], \
            f"tier {t}: {len(ks)} traces here, {tiers[t]['n_traces']} printed in panel b"

    # The bound the legend quotes, measured here rather than typed there. It is the
    # largest movement of a gap the panel argues for once every contaminated mark is
    # dropped, and `main` prints it.
    clean_shift = max(abs(gap_clean[c] - gap[c]) for c in lenient)
    # -- panel e ---------------------------------------------------------
    noto = notochord_designs()

    return dict(noto=noto,
                hum=hum, sim=sim, cln=cln, short=short, gap=gap, con=con,
                clean_shift=clean_shift, gap_clean=gap_clean, thinnest=thinnest,
                a_order=a_order, d_order=d_order, lenient=lenient, tiers=tiers,
                tier_order=tier_order, traces=traces, c_groups=c_groups, spread=spread,
                pooled=pooled, dev=dev, widest=widest, low=low,
                hum_marks=len(rows), hum_hinted=len(hum_hinted),
                hum_hinted_judged=hum_hinted_judged,
                printed_contam=None, printed_judged_n=None, d_thin_mm=None)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def ftext(fig, x_in, y_in, s, **kw):
    """Place text by absolute inches from the figure's top-left corner."""
    kw.setdefault("fontsize", SMALL)
    kw.setdefault("va", "center")
    return fig.text(x_in / W, 1 - y_in / H, s, **kw)


def text_w(fig, s, pt=SMALL):
    """Rendered width of *s* in inches, for a layout that must not be guessed."""
    t = fig.text(0, 0, s, fontsize=pt)
    w = t.get_window_extent(renderer=fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


#: One step above every other word on the page. The title carries the finding, so it has to
#: be the first thing the eye lands on; at SMALL it reads as one more row label.
TITLE_PT = 7


def title(fig, x_in, y_in, s, budget=None):
    """A panel title states the finding (R7), one type step above the panel's own text."""
    if budget is not None:
        w = text_w(fig, s, TITLE_PT)
        assert w < budget, f"title {s!r} is {w:.2f} in, wider than its {budget:.2f} in block"
    return ftext(fig, x_in, y_in, s, va="top", fontsize=TITLE_PT, color=STRUCT["text"])


def col_head(fig, y0, lines, right_in, budget=None, dys=(HEAD1_DY, HEAD2_DY)):
    """A column header, right-aligned on the column's own right edge.

    A header belongs over its column. One long header right-aligned on a narrow column
    overhangs it by most of an inch and ends up floating over the plot, where neither of
    two stacked lines can be told apart. Set over as many lines as it takes to stay
    inside *budget*, the stack sits above its own numbers and nothing else.

    *y0* is the PANEL's top edge and *dys* are offsets from it, not absolute positions on
    the page: without the offset every header in the figure stacked on row one's. Panel c
    passes its own pair, because it carries no key and its header sits higher than the
    three panels that do.

    Returns the stack's left edge, in inches, so a neighbour can be checked against it.
    """
    ys = [y0 + dys[0], y0 + dys[1]][-len(lines):]
    widest = max(text_w(fig, s) for s in lines)
    if budget is not None:
        assert widest < budget, \
            f"header {' / '.join(lines)!r} is {widest:.2f} in, over its {budget:.2f} in column"
    for y, s in zip(ys, lines):
        ftext(fig, right_in, y, s, ha="right", color=GREY["text"])
    return right_in - widest


def inch_axes(fig):
    """One transparent overlay whose data coordinates are inches from the top-left.

    Glyphs that belong to the page rather than to a plot (the gated wedge, the key
    markers, the rule under a column total) are drawn here, so they sit on the same grid
    as `ftext`.
    """
    ax = fig.add_axes([0, 0, 1, 1], zorder=6)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_axis_off()
    ax.patch.set_alpha(0.0)
    return ax


def wedge(ax, x, y, s=GATE_S, color=GATE_COL):
    """A right-pointing filled triangle: this row's item is gated (R6)."""
    ax.add_patch(Polygon([(x, y - s), (x, y + s), (x + s * 1.5, y)],
                         closed=True, fc=color, ec="none", zorder=7))


def key_row(fig, ax, x, y, items, gap=KEY_GAP, pad=KEY_PAD):
    """Draw a frameless key along one line (R3, R4). Returns the right edge, in inches.

    An item is ``(kind, colour, label)``, or ``(kind, colour, label, opts)`` where *opts*
    carries a glyph's own size or its bar colour. A glyph here is drawn exactly as the
    panel draws it: the accent entry in panel a is the panel's dot-and-bar in navy, not a
    navy rectangle, because a key that shows a mark the panel does not contain leaves a
    reader deciding how many marks the panel has.

    EVERY GLYPH'S INK STARTS AT *x* AND ENDS AT THE ADVANCE, so *pad* and *gap* are the
    white a reader actually sees. They were not: the wedge's advance was 0.082 in for
    0.051 in of ink, which opened the gap to its own label to 2.2 mm, and the dot of a
    left-anchored dot-and-bar hung its own radius LEFT of x, which closed the gap from the
    label before it to 1.1 mm. In panel a's key the word "gated" therefore sat twice as
    close to the NEXT entry's glyph as to the wedge it labels, and the open ring fell
    1.61 mm after "simulated" and 1.35 mm before "bar", a quarter-millimetre margin
    deciding which of two labels it belonged to. Panel d's key on the same page grouped
    correctly, so the plate taught two opposite grouping rules. Both keys now run panel d's
    numbers: *pad* under a millimetre, *gap* two and a half.
    """
    assert gap > pad * 1.5, \
        f"key: {pad:.3f} in from a glyph to its own label against {gap:.3f} in between " \
        "entries; the key groups by proximity and would group the wrong pairs"
    for item in items:
        kind, colour, label = item[0], item[1], item[2]
        opts = item[3] if len(item) > 3 else {}
        if kind == "swatch":
            ax.add_patch(Rectangle((x, y - 0.032), 0.062, 0.064, fc=colour,
                                   ec="none", zorder=7))
            x += 0.062
        elif kind == "bar":
            # The plot's own bar, at the plot's own proportions. A square swatch would
            # key the colour and not the mark, and in panel a the colour is carried by a
            # bar and by the number beside it, both of which this entry stands for.
            ax.add_patch(Rectangle((x, y - 0.0235), 0.130, 0.047, fc=colour,
                                   ec="none", zorder=7))
            x += 0.130
        elif kind == "tick":
            ax.plot([x + 0.012] * 2, [y - 0.030, y + 0.030], lw=0.7, color=colour,
                    zorder=7, solid_capstyle="butt")
            x += 0.024
        elif kind == "note":
            # A key entry with NO GLYPH: it names a notation the panel's own text carries,
            # not a mark. Panel c's two navy labels print their denominator in brackets and
            # nothing else on the page does, so the brackets are keyed where the dot-area
            # key used to be and the panel keeps one key line.
            pass
        elif kind in ("dotbar-l", "dotbar-r"):
            # The panel's whole mark in one glyph: the dot is the human rate, the bar runs
            # to the simulated rate. Drawing them apart would key two marks that never
            # appear apart.
            #
            # The dot sits at an END, because that is the only place it ever sits. Keyed
            # with the dot CENTRED in the bar, the glyph drew a form no row contains, and
            # a dot centred in a bar is the standard grammar for a point estimate with a
            # symmetric interval: the key invited a reader to take all fifteen rows as
            # rates with error bars, in a figure that draws no intervals anywhere.
            #
            # ONE DIRECTION IS KEYED. Two entries, one per direction, read as two marks:
            # "human → simulated" names the mapping and "simulated lower" names a case, so
            # the key listed four entries for two glyphs and the second taught nothing the
            # first had not. The mirrored rows are the same mark drawn the other way round.
            #
            # *opts* may carry the BAR's colour. Panel a's accent entry is the same glyph
            # in navy, because every navy mark in the panel is a navy bar with the same
            # near-black dot on it; drawn as a bare navy rectangle the key showed a mark
            # the panel does not contain and left a reader to decide whether the rows
            # carried a third glyph.
            # The dot overhangs the bar's cap by its own radius at whichever end it sits
            # on, so BOTH ends of the glyph are measured on the dot and not on the bar.
            # Keyed off the bar, a left-anchored dot reached a radius back into the white
            # before it and a right-anchored one sat half a millimetre from its own label.
            r = HUM_MS / 72.0 / 2
            w = 0.130
            bx = x + (r if kind == "dotbar-l" else 0.0)
            ax.add_patch(Rectangle((bx, y - 0.0235), w, 0.047,
                                   fc=opts.get("bar", QUIET_BAR), ec="none", zorder=7))
            ax.plot([bx if kind == "dotbar-l" else bx + w], [y], "o", ms=HUM_MS,
                    mfc=colour, mec=colour, mew=0, zorder=8)
            x += w + r
        elif kind == "dot":
            ms = opts.get("ms", 3.0)
            mew = opts.get("mew", 0.4)
            half = ms / 72.0 / 2 + mew / 144.0
            ax.plot([x + half], [y], "o", ms=ms, mfc=colour,
                    mec=opts.get("mec", "white"), mew=mew, zorder=7)
            x += 2 * half
        elif kind == "hair":
            # Panel e's connector, at the weight the panel draws it. It is keyed because
            # the one thing a reader must not do with it is read it as an interval, and a
            # line with a named length is a line that has been given a job.
            lw = opts.get("lw", E_LINK_MM / MM_PER_IN * 72.0)
            w = 0.130
            ax.plot([x, x + w], [y] * 2, lw=lw, color=colour, zorder=7,
                    solid_capstyle="butt")
            x += w
        elif kind == "ring":
            # The dot a row draws when its bar is too short to print: an OPEN circle, which
            # says "too small to draw" where a filled dot says "no difference". It is keyed
            # because it is a glyph, and an unkeyed glyph is the fault the accent entry two
            # places along was added to fix.
            # The stroke is centred on the circle, so the ring's ink is half of it wider
            # than the marker on each side.
            half = HUM_MS / 72.0 / 2 + RING_MEW / 144.0
            ax.plot([x + half], [y], "o", ms=HUM_MS, mfc="white", mec=colour,
                    mew=RING_MEW, zorder=7)
            x += 2 * half
        elif kind == "wedge":
            # The wedge is as wide as it is drawn, and no wider: its advance used to carry
            # 0.031 in of invisible margin, which is the whole reason "gated" sat closer to
            # the next entry's glyph than to the wedge it labels.
            wedge(ax, x, y, color=colour)
            x += GATE_S * 1.5
        ftext(fig, x + pad, y, label, ha="left", color=STRUCT["text"])
        x += pad + text_w(fig, label) + gap
    return x - gap


def row_axis(fig, x_in, y_in, w_in, h_in, n_rows, lo, hi, ticks, labels, axlabel=None):
    """A row-per-item rectangle: a value on x, one row per unit of y, counted downward.

    The limits give each end row a full row of air above the spine, so the first and
    last marks do not merge with the axis rule.

    THE RULE ENDS ON THE OUTERMOST TICK, in every panel. Drawn to the axis limits instead,
    the five plots on the page ran four different conventions: a and d ended on their last
    tick to 0.04 mm, b overhung 2.75 and 2.84 mm, c overhung 5.63 mm at the left with no
    dot inside it, and e overhung 8.17 mm at the right — 4.7 mm of rule past the largest
    dot in the panel. A rule that runs past its last tick is a rule a reader cannot read a
    value off, and five rules that overhang by five different amounts say the overhang
    means something. The limits still carry the air the end marks need; only the ink stops.
    """
    ax = ax_at(fig, x_in, y_in, w_in, h_in, frame=True)
    tidy(ax, keep=("bottom",))
    ax.set_xlim(lo, hi)
    ax.set_ylim(n_rows + 0.5, -0.5)
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels, fontsize=SMALL)
    ax.spines["bottom"].set_color(GREY["rule"])
    ax.spines["bottom"].set_bounds(ticks[0], ticks[-1])
    ax.tick_params(colors=GREY["text"], labelcolor=STRUCT["text"])
    if axlabel:
        ftext(fig, x_in + w_in / 2, y_in + h_in + AXLAB_DY, axlabel,
              ha="center", color=STRUCT["muted"])
    return ax


def row_pitch(h_in, n_rows):
    """Inches per row for a `row_axis` of *n_rows*."""
    return h_in / (n_rows + 1)


def to_in(v, lo, hi, x_in, w_in):
    """Inches from the figure's left edge for a value drawn on a `row_axis`."""
    return x_in + (v - lo) / (hi - lo) * w_in


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def panel_a(fig, ov, D):
    """Human against simulated pass rate: a dot on the human rate, a bar to the simulated."""
    x0, y0 = COL_L_X, ROW1_Y
    panel_letter(fig, "a", x0 / W, 1 - (y0 + LET_DY) / H)
    # The title names only numbers the gap column prints: 0.37 on BIO-5 and 0.34 on BIO-6.
    # MOST lenient, not lenient: eleven of the fifteen signed differences are positive, so
    # "lenient on three items" was a claim the column under it contradicted eight times.
    title(fig, x0, y0 + TITLE_DY,
          "Simulated reviewers are most lenient on three items, by 0.34 to 0.37",
          budget=COL_L_W)

    px, pw = x0 + A_PLOT, A_PLOT_W
    ax = row_axis(fig, px, y0 + PLOT_DY, pw, ROWS_H, 15,
                  # Both ends of every mark sit on this axis: the dot is the human rate
                  # and the bar's cap the simulated one, so the label names both. Called
                  # "pass rate" here and "human pass rate" under panel c, one quantity
                  # carried two names inside one page column.
                  RATE_LO, RATE_HI, RATE_TICKS, RATE_TICK_LABELS,
                  "pass rate, human and simulated")
    pitch = row_pitch(ROWS_H, 15)
    per_rate_mm = pw / (RATE_HI - RATE_LO) * MM_PER_IN

    humn_l = x0 + A_HUMN_R - max(text_w(fig, str(D["hum"][c]["n"])) for c in F.ITEMS)
    name_budget = humn_l - (x0 + A_SHORT) - 0.05
    code_gut = A_SHORT - A_CODE - max(text_w(fig, c) for c in F.ITEMS)
    assert code_gut > 0.04, \
        f"panel a: {code_gut:.3f} in between the item code and the rubric label"
    assert A_CODE - GATE_S * 1.5 > 0.03, "panel a: the gated wedge touches the item code"

    # THE BAR A READER CAN SEE is the part of it outside the dot, and that is what the
    # floor is measured on. DEC-7's +0.02 draws 1.02 mm of bar under a dot 1.27 mm across,
    # so 0.42 mm reaches the paper and the row prints as a bare dot, which is this panel's
    # mark for no difference. Those rows draw an OPEN RING instead: a reader sees that the
    # bar is too small to draw, and reads the size off the signed number the row prints.
    dot_mm = HUM_MS / 72.0 * MM_PER_IN
    vis_mm = {c: abs(D["gap"][c]) * per_rate_mm - dot_mm / 2 for c in F.ITEMS}
    ring = {c for c in F.ITEMS if vis_mm[c] < BAR_VIS_MIN_MM}
    short_num = []
    for i, c in enumerate(D["a_order"]):
        y = i + 0.5
        hot = c in D["lenient"]
        ty = y0 + PLOT_DY + (i + 1) * pitch
        if c in F.GATED:
            wedge(ov, x0 + A_FLAG, ty)
        # Every label is the same tone. The three rows the panel exists for are marked by
        # a bar and a number that are DARKER than their neighbours, never by type that is
        # lighter than the type beside it.
        ftext(fig, x0 + A_CODE, ty, c, color=STRUCT["text"])
        assert text_w(fig, D["short"][c]) < name_budget, \
            f"panel a: {D['short'][c]!r} is wider than its {name_budget:.2f} in column"
        ftext(fig, x0 + A_SHORT, ty, D["short"][c], color=STRUCT["text"])
        # The human judged n, against the plot's left spine: the denominator of the DOT.
        ftext(fig, x0 + A_HUMN_R, ty, str(D["hum"][c]["n"]), ha="right",
              color=GREY["text"])

        # The mark: a dot on the human rate and a bar running to the simulated rate. The
        # dumbbell this replaces encoded the sign in which of two 1.06 mm circles was
        # filled, and on DEC-7 the two circles were 1.30 mm apart, so they overlapped.
        h, s = D["hum"][c]["judged"], D["sim"][c]["judged"]
        ax.barh(y, s - h, left=h, height=BAR_H, color=NAVY if hot else QUIET_BAR,
                edgecolor="none", linewidth=0, zorder=2, clip_on=False)
        if c in ring:
            ax.plot([h], [y], "o", ms=HUM_MS, mfc="white", mec=STRUCT["text"],
                    mew=RING_MEW, zorder=3, clip_on=False)
        else:
            ax.plot([h], [y], "o", ms=HUM_MS, mfc=STRUCT["text"], mec=STRUCT["text"],
                    mew=0, zorder=3, clip_on=False)

        # No de-contamination tick. It marked a displacement the print cannot hold: BIO-6
        # does not move at all, DEC-1 moves 0.0002 (0.005 mm on this ruler) and BIO-5
        # moves 0.0118 (0.60 mm). Two of the three ticks landed on the bar cap and read as
        # a clipping artifact, the third read as a notch cut out of the bar, and the three
        # of them took one of only three key entries. `load` still computes the clean
        # rates and asserts the bound; the legend states it. A control a reader can check
        # in prose beats a mark a reader cannot see.

        # Every row prints its signed difference, and every row prints its contamination,
        # including the six zeroes: a blank cell does not say whether the value is zero or
        # was never computed. The numerator is the contaminated marks that are JUDGED, so
        # it and the denominator count the same population, and the separator is the word
        # the header uses, so the column and its header cannot read as two quantities.
        ftext(fig, x0 + A_GAP_R, ty, signed(D["gap"][c]), ha="right",
              color=NAVY if hot else GREY["text"])
        ftext(fig, x0 + A_CON_R, ty,
              f"{D['con']['judged'][c]} of {D['sim'][c]['n']}", ha="right",
              color=GREY["text"])
        short_num.append(c)

    # NO RULE AT THE SIGN CHANGE. A hairline ran the width of the labels, the plot and the
    # signed number at the one row where the difference turns negative. It carried no label
    # and no key entry, and it fell directly above VER-1, the only VER item in the figure,
    # so the available reading was a family divider, which is false: DEC-5, BIO-7 and DEC-4
    # sit below it too. It also stopped 1.7 mm short of the contaminated column, which read
    # as a table rule that had lost its last column. The sign is already carried twice, by
    # a signed number on every row and by a column sorted on it.
    assert any(D["gap"][c] < 0 for c in F.ITEMS) and any(D["gap"][c] > 0 for c in F.ITEMS), \
        "every item now falls on one side of zero; the sorted column no longer turns over"

    # THE FLOOR IS CHECKED ON THE DRAWN BAR, not on the printed number beside it. The old
    # guard asked whether a thin row printed a signed difference, and every row prints one,
    # so the check could not fail and DEC-7 reached the page as a bare dot. What is asserted
    # now is the thing the page shows: a row either clears the floor with visible bar or it
    # is one of the rows drawn as a ring, and no row the panel argues for is a ring.
    assert len(short_num) == len(F.ITEMS), "a row was drawn without its signed difference"
    for c in F.ITEMS:
        assert c in ring or vis_mm[c] >= BAR_VIS_MIN_MM, \
            f"panel a: {c} draws {vis_mm[c]:.2f} mm of bar past its dot, under the " \
            f"{BAR_VIS_MIN_MM} mm floor, and is not drawn as a ring"
    assert ring <= set(short_num), f"{sorted(ring)} draw no bar and print no number"
    assert len(ring) < len(F.ITEMS), "every row is a ring; panel a draws no bar at all"
    assert not (ring & D["lenient"]), \
        f"a row the panel argues for is under the bar floor: {sorted(ring & D['lenient'])}"
    assert min(vis_mm[c] for c in D["lenient"]) > 5.0, \
        "a lenient item's bar fell under 5 mm; it no longer reads as the panel's point"
    D["printed_contam"] = sum(D["con"]["judged"][c] for c in F.ITEMS)
    D["printed_judged_n"] = sum(D["sim"][c]["n"] for c in F.ITEMS)

    # The gap header is ONE line and ONE WORD, and it stays inside its own column. Set as
    # "simulated − human" it measured 0.71 in over a 0.30 in column, so 10.4 mm of it hung
    # directly over panel a's plot — 41 per cent of that plot's width, clearing the first
    # bar by 2.0 mm — while the plot's own axis label 50 mm below read "pass rate, human
    # and simulated". One rectangle carried two names and neither belonged to it. The two
    # populations are named by the key above and by that axis label, so the header only has
    # to say which quantity the column holds. The clearance is asserted, as the human-n
    # header's clearance of the label column already was.
    gap_head = "gap"
    col_head(fig, y0, [gap_head], x0 + A_GAP_R)
    assert x0 + A_GAP_R - text_w(fig, gap_head) > px + pw, \
        f"panel a: the gap header reaches {px + pw - (x0 + A_GAP_R - text_w(fig, gap_head)):.3f} " \
        "in back over the plot it does not label"
    # "of simulated n", not "of judged n". Both figures in this column count SIMULATED
    # marks and the header said only that they were judged, while panel d prints a human n
    # for the same items that disagrees in both directions (BIO-5 is 88 here and 113 there,
    # BIO-6 is 76 here and 64 there). A reader could not recover the rule from the pattern,
    # so each denominator column now names its population in its own header and panel a
    # carries both: the human n against the plot's left spine, the simulated n here.
    con_l = col_head(fig, y0, ["contaminated", "of simulated n"], x0 + A_CON_R,
                     budget=A_CON_R - A_GAP_R - 0.05)
    humn_head_l = col_head(fig, y0, ["human", "judged n"], x0 + A_HUMN_R)
    assert humn_head_l > x0 + A_SHORT, \
        "panel a: the human-n header reaches back over the rubric labels"
    assert x0 + A_HUMN_R < px, "panel a: the human-n column has run into the plot"
    # The gap header's right edge is its column's right edge, so the only thing that can
    # close the two headers up is the wider one reaching left across it.
    assert con_l - (x0 + A_GAP_R) > 0.05, \
        f"panel a: the two column headers are {con_l - x0 - A_GAP_R:.3f} in apart " \
        "and read as one block"

    # ONE RUN, FOUR ENTRIES, ONE SPACING. The accent entry used to be set apart and
    # right-aligned on the gap column, which put 6.69 mm between it and the entry before it
    # against 2.63 mm inside the run: a key groups by proximity and nothing else, so the
    # line read as two separate keys and the page carried three entry spacings against one
    # stated `KEY_GAP`. The accent entry is SECOND now, directly after the grey dot-and-bar
    # whose colour it varies, so the two dot-and-bars sit together and the leftover width
    # falls at the end of the row, where white reads as margin.
    #
    # FOUR GLYPHS, FOUR ENTRIES. The key used to carry two dot-and-bars, one per direction,
    # labelled "human → simulated" and "simulated lower": a mapping and a case, not two
    # marks, so four entries stood for two glyphs. One entry states the mapping and the
    # mirrored rows are the same mark drawn the other way round.
    #
    # Unkeyed, navy was learned wrong. The three navy bars are the top three rows of a
    # column sorted by the number they carry, and all three of those rows also carry the
    # gated wedge, so the key's only statement about colour was the wedge beside it: navy
    # = gated. BIO-4, BIO-7 and DEC-4 are gated and grey, six, fourteen and fifteen rows
    # down, which is three rows of agreement before the first counter-example.
    #
    # IT IS THE SAME GLYPH, IN NAVY. Drawn as a bare navy rectangle it dropped the dot that
    # every navy mark in the panel carries — BIO-5's dot sits on its navy bar like every
    # other row's — so a reader looking the navy bar up in the key found a mark the panel
    # does not contain, and had to decide whether the rows carried a third glyph. The key
    # shows ONE glyph in TWO colours, which is what the panel draws.
    end = key_row(fig, ov, x0, y0 + KEY_DY, [
        ("wedge", GATE_COL, "gated"),
        # The glyph carries the dot-and-bar mapping; spelling it out in the label too
        # ("human dot → simulated bar") pushed the key's right end over the gap column's
        # header, which is the collision the reordering was meant to end.
        ("dotbar-l", STRUCT["text"], "human → simulated"),
        ("dotbar-l", STRUCT["text"], "widest three", {"bar": NAVY}),
        # "bar < 1 mm", not "bar under 1 mm": the run has to clear the gap column's header
        # and the four entries are 1.7 mm over it spelled out. The symbol sits beside an
        # arrow in the entry two places left, so the key already reads in notation.
        ("ring", STRUCT["text"], f"bar < {BAR_VIS_MIN_MM:.0f} mm"),
    ], gap=KEY_GAP, pad=KEY_PAD)
    key_ceiling = x0 + A_GAP_R - text_w(fig, gap_head) - 0.08
    assert end < key_ceiling, \
        f"panel a: the key ends at {end:.2f} in and the gap header starts at " \
        f"{key_ceiling + 0.08:.2f} in; they read as one column"

    # The column's total, under the column, under a rule. A footer line that restated the
    # column in prose put the sum five inches from the parts it sums.
    foot = y0 + PLOT_DY + ROWS_H
    total = f"{D['printed_contam']} of {D['printed_judged_n']:,}"
    rule_l = min(con_l, x0 + A_CON_R - text_w(fig, total))
    ov.plot([rule_l, x0 + A_CON_R], [foot + 0.075] * 2, lw=0.5, color=GREY["rule"],
            zorder=7, solid_capstyle="butt")
    ftext(fig, x0 + A_CON_R, foot + 0.175, total, ha="right", color=GREY["text"])
    # The one thing the column cannot say about itself, under the column, in three words.
    # The contaminated marks are simulated, so what they move is the BAR's cap and not the
    # dot. This was a page footer at the foot of the whole figure, 150 mm below the panel
    # it describes and 2.2 mm under panel e's axis label, where it read as panel e's note.
    #
    # IT IS FOUR WORDS SHORTER THAN IT WAS, and the width is the whole reason. The note
    # and panel a's axis label sit 0.88 mm apart in baseline and ran 1.78 mm apart glyph
    # to glyph, which is four word spaces at this size, so the eye read "pass rate, human
    # and simulated included in the bars" as one line with an unexplained step in it. The
    # old comment claimed the note cleared the label by "0.25 in to its left"; that is the
    # distance between two column origins and not between two pieces of ink. What is
    # asserted now is the ink, and the floor is 4 mm. The sentence the note used to carry
    # is set out in full under panel c, where the left block is 91 mm wide.
    # "a's bars", not "the bars". Two panels on this page draw bars, and this note sits
    # 1.9 mm under an axis label that belongs to one of them, so the article named
    # neither. One letter costs nothing and the column's claim is then about one panel.
    note = "kept in a's bars"
    ftext(fig, x0 + A_CON_R, y0 + PLOT_DY + ROWS_H + A_NOTE_DY, note, ha="right",
          color=GREY["text"])
    axlab_r = px + pw / 2 + text_w(fig, "pass rate, human and simulated") / 2
    note_gap = x0 + A_CON_R - text_w(fig, note) - axlab_r
    assert note_gap > 4.0 / MM_PER_IN, \
        f"panel a: {note_gap * MM_PER_IN:.2f} mm of white between the axis label's last " \
        "glyph and the contamination note's first; the two read as one line"
    assert x0 + A_CON_R - text_w(fig, total) - axlab_r > 4.0 / MM_PER_IN, \
        "panel a: the column total has reached the axis label on its left"

    # THE PAGE DEFINES ITS RATE HERE, under the panel that draws the rate twice and one
    # leading below that panel's own axis label, so the two lines read as one block under
    # one plot. "pass rate" labels three axes on this plate and "judged" heads a column in
    # two panels, and nothing said that judged is yes plus no: the only route to the rule
    # was to match panel a's 113 for BIO-5 against panel d's 113, a hundred millimetres
    # away in a different row order, and infer it from panel d's five-category key.
    rate_def = "pass rate = yes / (yes + no); abstain and n/a excluded"
    ftext(fig, px + pw / 2, y0 + PLOT_DY + ROWS_H + A_NOTE2_DY, rate_def, ha="center",
          color=GREY["text"])
    assert px + pw / 2 + text_w(fig, rate_def) / 2 <= x0 + A_CON_R, \
        "panel a: the pass-rate definition runs past the left block's right edge"

    # WHERE THE CONTAMINATED MARKS ARE, under the only panel that draws one. The SI figure
    # owes every panel this statement and the page gave it for one: "kept in the bars" sat
    # under panel a's column, and two panels on the page draw bars. The sentence that named
    # the other three sat under PANEL C, 1.0 mm below panel c's axis label and 88.6 mm
    # below panel a's contaminated column, with panel d's note on the same baseline
    # describing panel d — so a reader who had just learned that a note belongs to the
    # panel above it read 120 contaminated cells into panel c's human marks.
    #
    # It NAMES ITS PANEL, and it answers for all five: a line that can only be read in
    # place is the fault it replaces, and the spec asks the plate to say whether the 120
    # are in or out of EACH panel. "no other panel draws one" is that answer in five
    # words — b, c and d draw the human marks, which carry no flag, and e draws no
    # reviewer mark at all. `main` prints the rest for the caption: what the word means,
    # how the 120 compose, and what the other four panels do draw.
    con_line = (f"{D['con']['total_judged']} of {D['con']['total_all']} contaminated "
                "marks are judged and stay in panel a's bars; no other panel draws one")
    assert text_w(fig, con_line) < COL_L_W, \
        f"panel a: {con_line!r} is wider than its {COL_L_W:.2f} in block"
    ftext(fig, x0, y0 + PLOT_DY + ROWS_H + A_NOTE3_DY, con_line, ha="left",
          color=GREY["text"])

    # The two numeric columns and the plot must stay apart on every row, not just on the
    # rows this build happens to draw widest.
    cap = to_in(RATE_HI, RATE_LO, RATE_HI, px, pw) + 0.02
    num_l = x0 + A_GAP_R - max(text_w(fig, signed(D["gap"][c])) for c in F.ITEMS)
    con_num_l = x0 + A_CON_R - max(
        text_w(fig, f"{D['con']['judged'][c]} of {D['sim'][c]['n']}") for c in F.ITEMS)
    assert num_l - cap > 0.06, f"panel a: {num_l - cap:.3f} in from the bar cap to the gap"
    assert con_num_l - (x0 + A_GAP_R) > 0.05, \
        f"panel a: {con_num_l - x0 - A_GAP_R:.3f} in between the gap and contaminated columns"
    # THE HUMAN-N COLUMN IS CHECKED ON BOTH ITS GUTTERS, in millimetres of paper. The old
    # pair of floors was 0.03 in against the plot and 0.04 in against the labels, that is
    # 0.76 and 1.02 mm, and the panel printed 1.07 and 1.69: VER-1's label and its number
    # stood two word spaces apart and read as one string, and the numbers sat inside the
    # plot's visual field. A column needs a column's white on both sides.
    gut_mm = 2.5
    widest_name_r = x0 + A_SHORT + max(text_w(fig, D["short"][c]) for c in F.ITEMS)
    for what, got in (("the plot's spine", px - (x0 + A_HUMN_R)),
                      ("the widest rubric label", humn_l - widest_name_r)):
        assert got * MM_PER_IN > gut_mm, \
            f"panel a: {got * MM_PER_IN:.2f} mm between the human-n column and {what}, " \
            f"under the {gut_mm} mm a column needs on each side"


def panel_b(fig, ov, D):
    """Each tier's distance from the pooled rate. Nine dots, one marked: the widest."""
    x0, y0 = COL_R_X, ROW1_Y
    panel_letter(fig, "b", x0 / W, 1 - (y0 + LET_DY) / H)
    # The title leads with HOW LITTLE EACH DOT RESTS ON and reports the widest deviation
    # second. "No-atlas tissue is the widest tier, 0.050 below pooled" made the maximum of
    # nine deviations the finding and drew no uncertainty anywhere: at human n = 102 a
    # naive binomial SE is 0.039, so 0.050 is about 1.3 SE, and less once the two-task
    # clustering is counted. An interval is not the fix. A naive binomial one would put
    # N at +/-0.078, wider than this whole axis, and it would still be wrong, because the
    # marks cluster in 2 traces. What the panel can honestly draw is the trace count, which
    # it already prints for all nine, so the title names the range and leaves the reader
    # to weigh the dots. Every number in it is read off the data.
    #
    # ONE WORD FOR ONE OBJECT: "traces", here and in the column header below. The column
    # counts the distinct runs in a tier and the page already called the same object a
    # trace three times — panel c's key line, panel c's title and panel d's axis label —
    # while this panel alone called it a task. Nothing on the page said the two words
    # meant one thing, so a reader comparing this column's 6 for lineage against panel c's
    # six dots in the lineage strip had to guess, and the builder's own assert carried
    # both names in one sentence.
    wid = D["widest"]
    trace_n = [v["n_traces"] for v in D["tiers"].values()]
    title(fig, x0, y0 + TITLE_DY,
          f"Each tier rests on {min(trace_n)} to {max(trace_n)} traces; "
          f"the widest is {abs(D['dev'][wid]):.3f} below",
          budget=COL_R_W)

    # Panel b carries no key, so its header and plot open 0.24 in higher than panel a's
    # and the plot keeps panel a's bottom edge. At the shared offsets the panel inherited
    # panel a's key slot and opened with an 8.7 mm blank band above its headers.
    px, pw = x0 + B_PLOT, B_PLOT_W
    # THE AXIS SAYS WHAT THE STATISTIC IS. A tier rate is yes over yes plus no across the
    # tier's own marks, which is not the mean of its traces' rates: the two agree to 0.003
    # on eight of nine tiers and disagree by 0.032 on N, because N's two traces carry 41
    # and 61 marks. N is the tier this title calls out, so the one row the panel argues
    # from is the row where the difference lives. Panel c used to hang the same nine
    # numbers over its nine strips of trace dots, where a mark centred over a strip reads
    # as the centre of that strip; it draws traces only now, and the weighting is stated
    # here, beside the dots that carry it.
    ax = row_axis(fig, px, y0 + NK_PLOT_DY, pw, NK_ROWS_H, 9,
                  DEV_LO, DEV_HI, DEV_TICKS, DEV_TICK_LABELS,
                  # Bracketed, because the subtraction is the axis and the weighting is
                  # the quantity: "tier pass rate over its marks − pooled" offers "marks
                  # minus pooled" as a reading, and the two nouns either side of the minus
                  # sign are then the wrong pair.
                  "(tier pass rate over its marks) − pooled")
    pitch = row_pitch(NK_ROWS_H, 9)

    # The only structural rule in the panel, and it marks the reference the axis is built
    # on rather than a bound on the data. It carries its own value (R4), set exactly as
    # panel c sets the same rule: this axis is a DISTANCE from the pooled rate, and
    # without the label the rate itself was printed only in panel c, in the other half of
    # the page, so a deviation read here could not be turned back into a pass rate.
    ax.plot([0.0, 0.0], [9.5, -0.5], lw=0.5, ls=(0, (2.2, 1.6)), color=GREY["mid"],
            zorder=1)
    # The caption's distance from its rule is set in INCHES and converted here, so panels b
    # and c print one caption at one distance. Set in each panel's own data units it was
    # 0.42 mm of white in this panel and 1.3 mm in panel c, and 0.42 mm is a number printed
    # against the rule it labels.
    #
    # WHICH SIDE IS DECIDED BY WHAT IS ON THE CAPTION'S OWN LINE, and the two panels come
    # out opposite. Here the right of the rule was spoken for by a "human n = dot area"
    # header that sat 3.6 mm above it, and two grey 6 pt lines that close read as one
    # block; the header is three words shorter now, and the assert below still measures
    # the clearance rather than assuming the shortening bought it. In panel c the left of
    # the rule was the side with ink on it. Each caption takes the half of its own line
    # that holds nothing else.
    cap_dx = CAP_DX_IN / pw * (DEV_HI - DEV_LO)
    ax.text(-cap_dx, -0.17, f"pooled {D['pooled']:.3f}", fontsize=SMALL,
            ha="right", va="center", color=GREY["text"], zorder=5)

    # Dot AREA is the tier's human n, the column the panel already prints. The encoding
    # therefore costs no new ink and no new column, and it draws the tier the title calls
    # out as the smallest dot on the panel, which is what its 2 traces and 102 marks are.
    n_ref = max(v["judged"] for v in D["tiers"].values())
    ms = {t: ms_for_n(v["judged"], n_ref, TIER_MS_MAX) for t, v in D["tiers"].items()}
    # NO WHITE EDGE. The edge exists to separate dots that touch, and these nine never do:
    # one dot per row, a row pitch of 14.7 pt and a largest dot of 6.0 pt. What it did
    # instead was take 0.4 pt off the fill of every dot, including the one the title names,
    # so tier N printed 0.76 mm of navy while the check beside it passed on the 2.89 pt
    # marker size. The floor is asserted on the FILL, which is what reaches the paper.
    mew = 0.0
    assert min(ms.values()) - mew >= MS_MIN_PT, \
        f"panel b: the smallest dot prints {min(ms.values()) - mew:.2f} pt of fill, under " \
        f"the {MS_MIN_PT} a printed dot needs"
    assert max(ms.values()) / 72.0 < pitch, \
        f"panel b: a {max(ms.values()):.1f} pt dot no longer fits its {pitch * 72:.1f} pt " \
        "row; the dots can touch and the white edge was what kept them apart"
    assert ms[wid] == min(ms.values()), \
        "panel b: the tier the title calls out is no longer the one with the fewest marks"

    for i, t in enumerate(D["tier_order"]):
        y = i + 0.5
        hot = t == wid
        ty = y0 + NK_PLOT_DY + (i + 1) * pitch
        ftext(fig, x0 + B_LET, ty, t, color=STRUCT["text"])
        ftext(fig, x0 + B_NAME, ty, F.TIER_NAME[t], color=STRUCT["text"])
        ax.plot([D["dev"][t]], [y], "o", ms=ms[t],
                mfc=NAVY if hot else CTX_DOT, mec="none", mew=mew,
                zorder=4 if hot else 3)
        if hot:
            # Direct labelling (R4): the title's number, printed beside the mark it
            # describes. Set to the RIGHT, into the panel's own empty half; to the left
            # lies the traces column. The offset clears the dot's EDGE, so a dot drawn
            # bigger does not walk into its own label.
            off = (ms[t] / 2 / 72.0 + 0.020) / pw * (DEV_HI - DEV_LO)
            ax.text(D["dev"][t] + off, y, signed(D["dev"][t], 3), fontsize=SMALL,
                    ha="left", va="center", color=NAVY, zorder=5)
        ftext(fig, x0 + B_TASK_R, ty, str(D["tiers"][t]["n_traces"]),
              ha="right", color=GREY["text"])
        ftext(fig, x0 + B_JUDG_R, ty, str(D["tiers"][t]["judged"]),
              ha="right", color=GREY["text"])

    # "human n", not "judged n": panel a's denominator column counts simulated marks and
    # this one counts human marks, and the same item gives different numbers under each.
    col_head(fig, y0, ["traces"], x0 + B_TASK_R, dys=(NK_HEAD2_DY, NK_HEAD2_DY))
    # "human n", and the header makes NO PROMISE ABOUT THE DOTS. It read "human n = dot
    # area", which is a reading instruction, and the channel cannot be read: the nine
    # diameters run 2.12, 2.12, 1.86, 1.78, 1.78, 1.61, 1.61, 1.44 and 1.27 mm, so seven of
    # the nine neighbouring pairs differ by 0.03 to 0.17 mm and no reader resolves that on
    # paper. What the area does deliver is the one comparison the title needs — the tier it
    # calls out is the smallest dot on the panel — and the count itself is printed in the
    # column this header sits over. The area stays, the promise goes, and `main` states the
    # mapping for the caption.
    judg_l = col_head(fig, y0, ["human n"], x0 + B_JUDG_R,
                      dys=(NK_HEAD2_DY, NK_HEAD2_DY))
    cap_r = to_in(-cap_dx, DEV_LO, DEV_HI, px, pw)
    assert judg_l - cap_r > 0.06, \
        "panel b: the human-n header has reached the pooled caption below it"
    assert abs(cap_r - to_in(0.0, DEV_LO, DEV_HI, px, pw)) >= CAP_DX_IN - 1e-9, \
        "panel b: the pooled caption is printed against the rule it labels"
    left = to_in(min(D["dev"].values()), DEV_LO, DEV_HI, px, pw)
    assert left - 0.03 > x0 + B_TASK_R, "panel b: the leftmost dot runs into the traces column"
    # The navy label may not reach the zero rule, or it reads as a caption for the rule.
    lab_r = to_in(D["dev"][wid] + 0.0045, DEV_LO, DEV_HI, px, pw) \
        + text_w(fig, signed(D["dev"][wid], 3))
    assert lab_r < to_in(0.0, DEV_LO, DEV_HI, px, pw) - 0.04, \
        "panel b: the widest tier's label has reached the zero rule"


def panel_c(fig, ov, D):
    """The 34 traces, grouped into their nine tiers, on panel c's own ruler."""
    x0, y0 = COL_L_X, ROW2_Y
    panel_letter(fig, "c", x0 / W, 1 - (y0 + LET_DY) / H)
    title(fig, x0, y0 + TITLE_DY,
          "Two traces, in different tiers, sit over 0.2 below pooled", budget=COL_L_W)

    # The tier letters and names sit in PANEL A'S two label columns, and the plot opens a
    # gutter right of the widest name. Held to panel a's plot rectangle, whose left edge is
    # set by rubric labels three times longer than a tier name, panel c right-aligned its
    # labels against that edge and carried a 17.6 by 49.1 mm block of white inside the
    # panel, while its plot ran 28 mm for 34 dots.
    #
    # The RIGHT edge is the left block's, not panel a's plot's, and the RULER is panel c's
    # own. Sharing panel a's three ticks and panel a's right edge put the two 1.00 ticks on
    # one vertical at scales 1.62 apart, and a reader carrying panel a's ruler down that
    # edge read every dot here about 0.10 low.
    c_name_x = A_SHORT
    c_let_x = A_CODE
    c_plot = c_name_x + max(text_w(fig, F.TIER_NAME[t]) for t, _ in D["c_groups"]) + C_GUTTER
    # THE LAST TICK LABEL IS CLAMPED INSIDE THE BLOCK. A tick label is centred on its tick,
    # so a spine ruled out to the block's edge hangs half a label past it: panel c's "1.0"
    # reached 1.4 mm beyond `C_RIGHT` and the page's gutter came out 7.12 mm between the
    # blocks in row 1 and 5.84 mm in row 2, a step a reader sees as two different columns.
    # The spine stops half that label short and the label's own right edge lands on the
    # block, which is where panel a's contaminated column ends.
    half_last = text_w(fig, C_RATE_TICK_LABELS[-1]) / 2
    px, pw = x0 + c_plot, C_RIGHT - c_plot - half_last
    assert pw > A_PLOT_W + 0.3, \
        f"panel c: the plot is {pw:.2f} in against panel a's {A_PLOT_W:.2f}; the move " \
        "back into panel a's label columns bought nothing"
    assert abs((px + pw + half_last) - (x0 + C_RIGHT)) < 1e-9, \
        "panel c: the last tick label no longer ends on the left block's right edge"
    # No vertical may line the two rulers up, and no tick of one may fall on a tick of the
    # other. Both are checked, because both are how the false rhyme worked.
    a_right = COL_L_X + A_PLOT + A_PLOT_W
    assert abs((px + pw) - a_right) > 0.15, \
        "panel c's plot ends on panel a's; the two rulers line up again"
    for v in C_RATE_TICKS:
        cx = to_in(v, C_RATE_LO, C_RATE_HI, px, pw)
        for av in RATE_TICKS:
            ax_in = to_in(av, RATE_LO, RATE_HI, COL_L_X + A_PLOT, A_PLOT_W)
            assert abs(cx - ax_in) > 0.03, \
                f"panel c's {v} tick falls on panel a's {av} tick"
    # Panel c's plot opens 0.24 in higher than a and d and keeps their bottom edge, so the
    # band its missing key left is spent on the nine strips.
    ax = row_axis(fig, px, y0 + NK_PLOT_DY, pw, NK_ROWS_H, 9,
                  C_RATE_LO, C_RATE_HI, C_RATE_TICKS, C_RATE_TICK_LABELS,
                  # One name for the quantity, panel a's, with this panel's population.
                  "pass rate, human")
    pitch = row_pitch(NK_ROWS_H, 9)
    in_rate = pw / (C_RATE_HI - C_RATE_LO)  # inches per unit of pass rate

    # ONE STRIP PER TIER, not one row per trace. Ranked, the 34 traces climbed a diagonal
    # and left two empty corners whichever way the plot was turned, and rank is the one
    # thing about a trace a reader cannot use. Nine strips put the ink in nine lines, let
    # a dot be the size panel b's dots are, and say which tier each low trace came from.
    #
    # EVERY DOT IS ONE SIZE. Area was the trace's own human n here, on panel b's rule but
    # on panel c's own reference, and the page then ran two dot-area scales: panel b drew
    # tier N's 102 marks at 0.76 mm and this panel drew 41 of those same marks at 0.93 mm,
    # so a subset printed half again the area of the set holding it and a reader carrying
    # this panel's key up to panel b read L's 357 marks as about 97. Inside the panel the
    # channel did not resolve either: 34 traces spanning 41 to 70 marks reached the page at
    # three fill widths, 21 of the 34 identical, across 0.34 mm of diameter in all — and
    # the reconciliation this panel exists for, why tier N pools to 0.804 from traces at
    # 0.610 and 0.934, was asked to ride on that 0.34 mm. It rides on the two printed
    # denominators instead: the two traces the title names carry their own n in brackets,
    # and 41 against 63 is a number a reader can divide.
    ms = {k: TRACE_MS for k in D["traces"]}
    assert TRACE_MS - TRACE_MEW >= MS_MIN_PT, \
        f"panel c: a dot prints {TRACE_MS - TRACE_MEW:.2f} pt of fill, under the " \
        f"{MS_MIN_PT} a printed dot needs"

    marks, dodged = [], []
    step = DODGE_STEP * (TRACE_MS / 72.0) / pitch
    for i, (t, ks) in enumerate(D["c_groups"]):
        here = []
        for k in ks:                                  # sorted by rate, descending
            v = D["traces"][k][0]
            d = ms[k] / 72.0                          # this dot's own diameter
            for j in DODGE_LADDER:
                dy = j * step
                if all(((v - ov_v) * in_rate) ** 2 + ((dy - ov_dy) * pitch) ** 2
                       >= (0.92 * (d + ov_d) / 2) ** 2 for ov_v, ov_dy, ov_d in here):
                    break
            else:
                raise AssertionError(f"panel c: tier {t} cannot separate its traces")
            # A dodged dot must stay inside its own strip, or it joins the next tier's.
            assert abs(dy) < 0.45, f"panel c: {k} dodged {dy:.2f} rows out of tier {t}"
            here.append((v, dy, d))
            marks.append((k, v, i + 0.5 + dy))
            if j:
                dodged.append(k)
    assert len(marks) == 34, f"panel c drew {len(marks)} traces"

    # The pooled rate, named once on the page, in the panel whose dots scatter around it.
    ax.plot([D["pooled"]] * 2, [9.5, -0.5], lw=0.5, ls=(0, (2.2, 1.6)),
            color=GREY["mid"], zorder=0)
    # THE CAPTION SITS ON THE RULE'S RIGHT, where nothing else is. Set on the left it ended
    # 0.76 mm above tier L's rate triangle and horizontally over it: the numerals "0.854"
    # printed directly on top of a mark that encodes 0.8207, and the dashed rule the words
    # actually name stood 4.7 mm further right. The triangle was then nearly equidistant
    # between a label that is not its own and a trace dot that is not its own either. The
    # plot's right third carries no ink on this line, so the caption touches only its rule.
    cap_dx = CAP_DX_IN / in_rate          # the same 1.2 mm of white panel b now sets
    cap_s = f"pooled {D['pooled']:.3f}"
    cap_l = D["pooled"] + cap_dx
    cap_w = text_w(fig, cap_s) / in_rate
    ax.text(cap_l, -0.17, cap_s, fontsize=SMALL,
            ha="left", va="center", color=GREY["text"], zorder=5)
    assert cap_l + text_w(fig, cap_s) / in_rate < C_RATE_HI, \
        "panel c: the pooled caption runs off the right end of the plot"
    # Moving a caption off one mark can land it on another, so the clearance is measured
    # against every dot the panel draws rather than against the one that was in the way.
    # A dot whose x overlaps the caption must sit a clear half millimetre under it.
    cap_half_line = (SMALL / 72.0) / 2 / pitch
    cap_bot = -0.17 + cap_half_line
    dot_r_in = TRACE_MS / 2 / 72.0
    for k, v, y in marks:
        if v + dot_r_in / in_rate < cap_l or v - dot_r_in / in_rate > cap_l + cap_w:
            continue
        clear = ((y - dot_r_in / pitch) - cap_bot) * pitch * MM_PER_IN
        assert clear >= 0.5, \
            f"panel c: {k}'s dot is {clear:.2f} mm under the pooled caption"

    # One label per strip, ON the strip. A label set at a block's centre over several
    # rows belonged to no row a reader could point at; a label on its own strip cannot be
    # misread. Letter then name, in panel a's own two columns.
    #
    # THE STRIPS CARRY NO TIER RATE. Each one used to hang a triangle with its tip on its
    # tier's own rate, which is the quantity panel b plots: every tip equalled pooled plus
    # panel b's dot to 0.001, on nine of nine tiers, and no label on the page said the dots
    # and the triangles were one number. It was also the wrong form for the number it drew.
    # A mark centred over a strip of dots reads as the centre of those dots, and a tier
    # rate is pooled over the tier's MARKS: eight of the nine tips sat within 0.003 of
    # their own dots' mean, and tier N's sat 0.032 to the right of it, because N's two
    # traces carry 41 and 61 marks. N is the tier panel b's title calls out, so the single
    # row that disagreed was the row the page argues from. The rate is drawn once, in panel
    # b, on an axis 2.5 times this one's scale that names the weighting.
    for i, (t, _) in enumerate(D["c_groups"]):
        ty = y0 + NK_PLOT_DY + (i + 1) * pitch
        ftext(fig, x0 + c_let_x, ty, t, color=STRUCT["text"])
        ftext(fig, x0 + c_name_x, ty, F.TIER_NAME[t], color=STRUCT["text"])

    # The navy separates the two the title names. The white edge stays here, because two
    # traces of one tier can be dodged to within a dot of each other and the ring is what
    # holds them apart; the fill it leaves is checked against the floor above.
    for k, v, y in marks:
        hot = k in D["low"]
        ax.plot([v], [y], "o", ms=ms[k],
                mfc=NAVY if hot else CTX_DOT, mec="white", mew=TRACE_MEW,
                zorder=4 if hot else 3)

    # EVERY LABEL SITS ON ITS OWN DOT'S CENTRE LINE. The only choice is which side.
    #
    # The displaced case is gone. L5's inline slot was blocked by L1 at 0.750, so the label
    # dropped 0.44 of a row and a 0.25 mm leader was drawn back to the dot. At 170 mm the
    # leader disappears, and 0.44 of a 5.2 mm row is 2.1 mm, which is exactly where the
    # dodge sub-row sits: the label landed level with a grey dot at 0.951, 7 mm to its
    # right, and read as that dot's rate. A label two millimetres off its row is not a near
    # miss, it is a different row, and no hairline a printer can lose may be the only thing
    # saying otherwise. If neither side of the dot is clear the build fails and a person
    # decides, which is the right failure for a figure with two such labels in it.
    #
    # The box is the rendered text, half a line tall, grown by a marker radius on every
    # side, which is the room a dot needs to clear it. The pooled caption is an obstacle
    # like any dot, and so is the plot's own left spine.
    half_line = (SMALL / 72.0) / 2 / pitch              # ... likewise
    others = [(k, v, y, ms[k] / 2 / 72.0 / in_rate, ms[k] / 2 / 72.0 / pitch)
              for k, v, y in marks] + \
             [("pooled", cap_l + cap_w / 2, -0.17, cap_w / 2, half_line)]
    for k in D["low"]:
        v, y = next((mv, my) for mk, mv, my in marks if mk == k)
        # The two the title names print their OWN denominator beside their rate. The n of
        # the other 32 is carried by their area; these two are the panel's argument, and
        # the argument is weaker on 41 marks than it is on 63, which the label says.
        #
        # Parenthesised, not " on 63": spelled out, L5's label ran 0.013 in past the clear
        # paper in front of L1's dot at 0.750, and a navy label that reaches a grey dot is
        # read as that dot's number. The key two lines up is a dot with a bare count beside
        # it, so a bare count beside a dot is the panel's own notation by then.
        s = f"{k} {v:.3f} ({D['traces'][k][2]})"
        w_s = text_w(fig, s) / in_rate
        dot_x = ms[k] / 2 / 72.0 / in_rate
        # Clear of the dot's own EDGE, not its centre: at 4 pt the marker is 1.4 mm wide,
        # and an offset measured from the centre left 0.25 mm between the dot and the N.
        off = 0.014 + dot_x

        # A stated minimum of white between the label's last glyph and the next mark's
        # EDGE. Without it the test is satisfied by a gap of zero and the navy label on L5
        # ended one millimetre from a grey dot, which is close enough to read as that
        # dot's number. 0.04 in is a millimetre of clear paper at 170 mm.
        gap_in = 0.04
        pad = gap_in / in_rate

        def clear(lx):
            hx = lx + w_s
            return C_RATE_LO <= lx and not any(
                lx - ox - pad <= ov_v <= hx + ox + pad and abs(ov_y - y) < half_line + oy
                for ov_k, ov_v, ov_y, ox, oy in others if ov_k != k)

        # Right of the dot first, then left. Nothing else is offered.
        lx = next((c for c in (v + off, v - off - w_s) if clear(c)), None)
        assert lx is not None, \
            f"panel c: neither side of {k}'s dot is clear; its label cannot sit on its row"
        ax.text(lx, y, s, fontsize=SMALL, ha="left", va="center", color=NAVY, zorder=5)

    # One header line, over the label column, naming what the strips hold AND the panel
    # they share their rows with. Panels b and c run the same nine tiers in the same order,
    # so a tier is the same distance down both, and that row-for-row correspondence is the
    # whole tie between them now that panel c draws no tier rate. Named, it is a tie; left
    # to be noticed, it is a coincidence. It takes panel c's own offset, not the shared
    # one: the shared offset sits under a key row this panel does not have.
    col_head(fig, y0, ["34 traces, in b's nine tiers"], x0 + c_plot - C_GUTTER,
             dys=(NK_HEAD2_DY, NK_HEAD2_DY))

    # The one notation the panel uses, keyed on that same line and over the plot it belongs
    # to. The dot-area key went with the encoding it keyed, and the tier-rate key went with
    # the triangle: what is left is the brackets, which nothing else on the page uses. The
    # entry takes no accent; the accent is the two navy dots.
    key_end = key_row(fig, ov, px, y0 + NK_HEAD2_DY, [
        ("note", GREY["text"], "human n in brackets"),
    ], gap=KEY_GAP, pad=KEY_PAD)
    assert key_end < x0 + C_RIGHT, "panel c: the key runs past the plot's right edge"


def panel_d(fig, ov, D):
    """All 170 marks per item, stacked, heaviest coverage first."""
    x0, y0 = COL_R_X, ROW2_Y
    panel_letter(fig, "d", x0 / W, 1 - (y0 + LET_DY) / H)
    # Every item carries exactly 170 marks and every bar runs to 170. What is fewer on a
    # gated row is the JUDGED part of those marks, which is the dark yes-plus-no block
    # and the human-n column. Sorted by that n, the six gated rows are the bottom block,
    # so the title is read off the picture instead of off six scattered wedges.
    title(fig, x0, y0 + TITLE_DY, "Gated items are judged on fewer marks", budget=COL_R_W)

    # THE WEDGE IS KEYED HERE TOO, at the head of this panel's own key row. Keyed once, in
    # panel a, its only definition sat 111 mm away, in the other page column, above a
    # different plot, and panel d's title used the word "Gated" without ever attaching it
    # to the glyph: a reader working through panel d alone met six unexplained marks. One
    # word repeated once costs less than six marks a reader cannot resolve.
    end = key_row(fig, ov, x0, y0 + KEY_DY,
                  [("wedge", GATE_COL, "gated")]
                  + [("swatch", MARK_COLOUR[k], k) for k in MARK_KEY],
                  gap=KEY_GAP, pad=KEY_PAD)
    assert end < x0 + COL_R_W, \
        f"panel d: the key ends at {end:.2f} in and the block at {x0 + COL_R_W:.2f}"
    # "of 170" on the header, because the column holds the JUDGED part of each item's 170
    # marks and the shortfall is the panel's whole point. Without it the column read as a
    # count with no total and the 170 lived only on the axis.
    col_head(fig, y0, ["human n", "of 170"], x0 + D_N_R)

    bx, bw = x0 + D_BAR, D_BAR_W
    ax = ax_at(fig, bx, y0 + PLOT_DY, bw, ROWS_H, frame=True)
    tidy(ax, keep=("bottom",))
    ax.set_xlim(0, 170)
    ax.set_ylim(15.5, -0.5)
    ax.set_xticks([0, 85, 170])
    ax.spines["bottom"].set_color(GREY["rule"])
    ax.spines["bottom"].set_bounds(0, 170)
    ax.tick_params(colors=GREY["text"], labelcolor=STRUCT["text"])
    pitch = row_pitch(ROWS_H, 15)
    mm_per_mark = bw / 170 * MM_PER_IN

    code_r = 0.0
    for i, c in enumerate(D["d_order"]):
        ty = y0 + PLOT_DY + (i + 1) * pitch
        if c in F.GATED:
            wedge(ov, x0 + D_FLAG, ty)
        ftext(fig, x0 + D_CODE, ty, c, color=STRUCT["text"])
        code_r = max(code_r, D_CODE + text_w(fig, c))
        # EVERY DRAWN WIDTH IS A COUNT. A non-zero segment under 3 marks used to be drawn
        # at 3 with the excess taken off the row's yes block, which inflates the small
        # segment and makes the 0 / 85 / 170 axis a false ruler for the dark block a reader
        # actually measures: BIO-1 drew yes plus no as 163.9 marks while the column 12 mm
        # to its left printed 168, and seven rows carried the error. One mark is 0.221 mm
        # and prints as a hairline, which is what one mark in 170 looks like. No white
        # edge: at this scale it would eat the segment it separates.
        n = {k: D["hum"][c][MARK_FIELD[k]] for k in MARK_KEY}
        assert sum(n.values()) == 170, f"panel d: {c} draws {sum(n.values())}"
        left = 0
        for k in MARK_KEY:
            if n[k]:
                ax.barh(i + 0.5, n[k], left=left, height=0.70, color=MARK_COLOUR[k],
                        edgecolor="none", linewidth=0, zorder=2)
            left += n[k]
        # The bar's judged part is the number printed beside it, to the mark. This is the
        # check the floor made impossible and the stale docstring claimed was already true.
        assert n["yes"] + n["no"] == D["hum"][c]["n"], \
            f"panel d: {c} draws {n['yes'] + n['no']} judged marks and prints " \
            f"{D['hum'][c]['n']}"
        ftext(fig, x0 + D_N_R, ty, str(D["hum"][c]["n"]), ha="right", color=GREY["text"])

    # The n column moved into the gutter, so it has to clear the code column on its left
    # and the bar on its right.
    n_l = D_N_R - max(text_w(fig, str(D["hum"][c]["n"])) for c in F.ITEMS)
    assert n_l - code_r > 0.05, \
        f"panel d: {n_l - code_r:.3f} in between the item code and the human n"
    assert D_BAR - D_N_R > 0.05, "panel d: the human n column runs into the bar"

    # The segment that touches the 170 end is the palest of the five, so a one-mark
    # sliver there is a faint hairline rather than the gold tick it used to read as.
    ends = {MARK_KEY[max(j for j, k in enumerate(MARK_KEY) if D["hum"][c][MARK_FIELD[k]])]
            for c in F.ITEMS}
    assert ends == {MARK_KEY[-1]}, \
        f"the bars no longer all end in {MARK_KEY[-1]!r}; they end in {sorted(ends)}"

    # The axis label carries the arithmetic behind its own 170 tick. Nothing on the page
    # said where 170 came from, and the human reviewer count appeared nowhere at all. It
    # belongs here: it explains one tick, and it sits under that tick.
    n_rev = 170 // len(D["traces"])
    assert n_rev * len(D["traces"]) == 170, \
        f"{len(D['traces'])} traces no longer divide the 170 marks an item carries"
    axlab = f"marks per item ({len(D['traces'])} traces × {n_rev} reviewers)"
    # Centred on the bar, this is the widest string in the right block and the only one
    # that can reach the trim. The margin is checked, not trusted.
    assert bx + bw / 2 + text_w(fig, axlab) / 2 < W - M_R, \
        f"panel d: {axlab!r} runs into the right margin"
    ftext(fig, bx + bw / 2, y0 + PLOT_DY + ROWS_H + AXLAB_DY, axlab,
          ha="center", color=STRUCT["muted"])
    # The "170" tick label is the rightmost ink on the page. Its own clearance of the trim
    # is what the right margin was raised to 0.18 in for, so it is measured here.
    tick_r = bx + bw + text_w(fig, "170") / 2
    assert W - tick_r > 0.14, \
        f"panel d: the 170 tick label stops {W - tick_r:.3f} in from the trim"

    # NO SECOND AXIS LINE. It stated the segment floor, and there is no floor: the bar is
    # the count. The thinnest segment the page draws is one mark, and `main` prints it in
    # millimetres so that what a hairline on this plate means is on the record.
    D["d_thin_mm"] = D["thinnest"] * mm_per_mark


def panel_e(fig, ov, D):
    """The six notochord designs at both epsilons, one row each, eps = 0 printed.

    Figure 1c draws ln(T+0.1) - ln(B+0.1), because that is the objective the optimiser ran
    on. Every notochord artifact the project has stored carries ln(T) - ln(B), so a reader
    holding one of those files cannot find its numbers anywhere in the paper. This panel is
    where they are, and it draws both conventions on one ruler so that what the convention
    costs is a thing to look at: every design moves left by about 0.3 and none changes
    place.
    """
    E = D["noto"]
    x0, y0 = M_L, ROW3_Y
    panel_letter(fig, "e", x0 / W, 1 - (y0 + LET_DY) / H)
    # The finding, not the variable: the stored convention is an alternative reading of the
    # same molecules, it moves every one of them by a MEASURED amount, and it reorders none.
    #
    # THE TITLE NO LONGER SPELLS THE TWO FORMULAE. It named two notations and left the
    # finding to be inferred, while the notations themselves had to be carried 60 mm to the
    # right to reach the marks they describe. Each formula now sits beside the dot that
    # draws it, on the key line, and the title says what the panel found.
    #
    # FIVE DISTINCT DESIGNS, not six. The panel draws six rows and its own brace says the
    # top two are one sequence, so a title claiming a rank over six contradicted the brace
    # under it: five molecules were ranked and one of them was scored twice.
    shift_lo = min(d["g0"] - d["g1"] for d in E["rows"])
    shift_hi = max(d["g0"] - d["g1"] for d in E["rows"])
    title(fig, x0, y0 + E_TITLE_DY,
          f"The stored log-gap runs {shift_lo:.2f} to {shift_hi:.2f} above Fig. 1c's and "
          f"ranks the {E['n_distinct_word']} distinct designs alike",
          budget=W - M_L - M_R)

    # THE COLUMNS ARE SOLVED FOR, right to left, from the one string that must land on the
    # page's right margin. Laid out from a typed 4.33 in value column, panel e's ink stopped
    # 27.2 mm short of the trim while the two rows above stopped 4.5 and 6.1 mm short, so
    # the page's right edge stepped in by 21 mm at the last row and the panel printed as a
    # narrow strip under two full-width ones. The plot takes what is left, which is 25 per
    # cent more ruler for the same six rows.
    note = "byte-identical sequences"
    e_note = (W - M_R - x0) - text_w(fig, note)
    e_brace = e_note - E_NOTE_GAP - E_BRACE_W
    e_val_r = e_brace - E_BRACE_GAP
    # TWO VALUE COLUMNS, ONE PER MARK. The panel draws two marks on every row and printed
    # one number, the stored one, so the row's other mark — the one Figure 1c plots and
    # the one this panel's title leads with — reached the page unlabelled. A reader
    # carrying random_seed_42's 1.404 from Figure 1c found a near-black dot at 1.725 on an
    # axis headed log-gap, and had to decide whether the two figures disagreed.
    #
    # Each column's header is wider than the numbers under it, so the gutters are the
    # HEADERS' widths, measured here and not typed: a header right-aligned on a narrow
    # column otherwise hangs back over the plot. The headers carry NO DOT any more: the
    # dots went 11 to 80 mm from the marks they key, and they key the marks, so they sit
    # on the key line at the plot's own left spine instead.
    head_w = {E_HEAD_FIG1C: text_w(fig, E_HEAD_FIG1C),
              E_HEAD_STORED: text_w(fig, E_HEAD_STORED)}
    e_g0_r = e_val_r                                             # stored, the pale end
    e_g1_r = e_g0_r - head_w[E_HEAD_STORED] - E_COL_GAP          # as Fig. 1c, the dark end
    e_plot_w = (e_g1_r - head_w[E_HEAD_FIG1C] - E_HEAD_GUT) - E_PLOT
    px, pw = x0 + E_PLOT, e_plot_w
    assert pw > 3.0, f"panel e: {pw:.2f} in of plot is less than the strip had before"
    # "log-gap, ln": the title and the key spell two formulae in ln and the axis said only
    # "log-gap", so nothing on the page ruled out log10 and the numbers a reader is here to
    # trace could not be checked against their own axis.
    ax = row_axis(fig, px, y0 + E_PLOT_DY, pw, E_ROWS_H, E_ROWS,
                  GAP_LO, GAP_HI, GAP_TICKS, GAP_TICK_LABELS, "log-gap, ln")
    pitch = row_pitch(E_ROWS_H, E_ROWS)
    in_gap = pw / (GAP_HI - GAP_LO)
    # The panel carries no accent, so the whole distinction between its marks is lightness,
    # and it has to survive the colour being thrown away like every other distinction on
    # the page (R10). The connector is in the ladder too, because it is the third tone.
    for a, b in [(STRUCT["text"], CTX_DOT), (CTX_DOT, QUIET_BAR)]:
        assert lstar(b) - lstar(a) >= EMPH_L_MIN, \
            f"panel e: {lstar(b) - lstar(a):.1f} points of L* between two of its tones"
    # THE CONNECTOR MAY NOT BE PANEL A'S BAR. Same grey, same height, same round cap, a
    # dark dot on one end and a second dot on the other: that is the estimate-and-interval
    # glyph, and panel a keys it 100 mm above as "human → simulated". This panel has no
    # interval to draw — the two ends are two formulae applied to one sequence — so the
    # mark is a hairline a third of the bar's weight, in a tone the bar cannot be mistaken
    # for, with butt caps.
    assert lstar(QUIET_BAR) - lstar(E_LINK) >= 10.0, \
        f"panel e: the connector is {lstar(QUIET_BAR) - lstar(E_LINK):.1f} points of L* " \
        "from panel a's bar grey; the two read as one mark"
    link_lw = E_LINK_MM / MM_PER_IN * 72.0
    assert E_LINK_MM <= BAR_H * pitch * MM_PER_IN / 5.0, \
        f"panel e: the connector is {E_LINK_MM} mm against a bar of " \
        f"{BAR_H * pitch * MM_PER_IN:.2f} mm; it reads as a bar again"
    assert E_LINK_MM <= HUM_MS / 72.0 * MM_PER_IN / 5.0, \
        f"panel e: the connector is {E_LINK_MM} mm against a dot of " \
        f"{HUM_MS / 72.0 * MM_PER_IN:.2f} mm; the dots no longer outweigh the line"

    # ONE ROW, TWO READINGS, AND A LINE THAT SAYS SO. The dark dot is Figure 1c's value,
    # which is the number a reader arrives holding; the pale dot is the stored one; the
    # hairline between them is the convention's shift and carries its own key entry.
    #
    # The names are RIGHT-ALIGNED on the plot's spine. Left-aligned on the margin, the row
    # whose mark sits furthest right was also the row whose label stopped shortest, so the
    # three top rows each opened 43 to 46 mm of unguided white at a 2.86 mm row pitch.
    name_r = x0 + E_PLOT - E_NAME_GUT
    name_l = name_r - max(text_w(fig, d["name"]) for d in E["rows"])
    assert name_l > x0, \
        f"panel e: the widest design name reaches {x0 - name_l:.2f} in past the margin"
    for i, d in enumerate(E["rows"]):
        y = i + 0.5
        ty = y0 + E_PLOT_DY + (i + 1) * pitch
        ftext(fig, name_r, ty, d["name"], ha="right", color=STRUCT["text"])
        ax.plot([d["g1"], d["g0"]], [y, y], lw=link_lw, color=E_LINK, zorder=2,
                solid_capstyle="butt")
        # No white edge on either dot: each sits ON an end of the connector, and a white
        # ring there printed as a hole punched in the line rather than as a mark.
        ax.plot([d["g0"]], [y], "o", ms=HUM_MS, mfc=CTX_DOT, mec=CTX_DOT, mew=0,
                zorder=3)
        ax.plot([d["g1"]], [y], "o", ms=HUM_MS, mfc=STRUCT["text"], mec=STRUCT["text"],
                mew=0, zorder=4)
        # EVERY MARK ON THE ROW PRINTS ITS OWN NUMBER, under the header that names its
        # convention, in the order the marks sit in: Figure 1c's first, the stored one on
        # the right beside the brace that counts the molecules.
        ftext(fig, x0 + e_g1_r, ty, f"{d['g1']:.3f}", ha="right", color=GREY["text"])
        ftext(fig, x0 + e_g0_r, ty, f"{d['g0']:.3f}", ha="right", color=GREY["text"])

    # NO FLOATING CAPTION. One ran over the top row, centred on the pale dot, 30.8 mm
    # wide across a row 2.5 mm tall: 52 per cent of it hung over the bar it did not label
    # and the descender of its "g" met the bar's top edge, so it read as the bar's name.
    # Both ends are labelled from the value columns now, each under a header carrying its
    # own dot, which is the same direct labelling with none of the overlap.

    # The pair that is ONE MOLECULE. The two rows carry the same 1.725 because they are
    # the same 200 bases scored twice, which `notochord_designs` proves from the FASTA
    # rather than from the scores. Without the brace the repeat reads as a typo, and a
    # reader counting designs counts six where the campaign shipped five.
    y1 = y0 + E_PLOT_DY + pitch
    y2 = y0 + E_PLOT_DY + 2 * pitch
    bx = x0 + e_brace
    ov.plot([bx, bx + E_BRACE_W, bx + E_BRACE_W, bx], [y1, y1, y2, y2], lw=0.5,
            color=GREY["rule"], zorder=7, solid_capstyle="butt")
    assert [d["name"] for d in E["rows"][:2]] == list(E["dup"]), \
        f"the duplicate pair is no longer the top two rows: {E['dup']}"
    ftext(fig, x0 + e_note, (y1 + y2) / 2, note, ha="left", color=GREY["text"])
    # The note's right edge IS the page's right margin, which is what the layout was solved
    # for, so the panel ends where the two rows above it end.
    assert abs((x0 + e_note + text_w(fig, note)) - (W - M_R)) < 1e-9, \
        "panel e: the panel's last ink no longer lands on the page's right margin"

    # THE KEY OPENS ON THE PLOT'S LEFT SPINE, over the marks it explains, and it carries
    # all three of them: the two dots, each beside its own formula, and the hairline with
    # the shift it measures. Set as two dots over the value columns, the panel's only key
    # sat 11 to 80 mm right of and above the first mark it keyed, and the dot that was
    # supposed to say "this end is Figure 1c's" arrived after the reader had already read
    # the row as a range.
    key_end = key_row(fig, ov, px, y0 + E_HEAD_DY, [
        ("dot", STRUCT["text"], f"{E_HEAD_FIG1C}, {EPS1_NAME}", {"ms": HUM_MS, "mew": 0}),
        ("dot", CTX_DOT, f"{E_HEAD_STORED}, {EPS0_NAME}", {"ms": HUM_MS, "mew": 0}),
        # "shift", and not "shift, 0.26 to 0.34". The title 3 mm above this line opens
        # with that same range, so the panel printed one number twice, 3 mm apart, and
        # the entry's job is to say that the line is a shift and not an interval.
        ("hair", E_LINK, "shift"),
    ])

    # The two value headers, in the two words the key has just defined. "stored" is the
    # word that ties the right column to the artifacts the panel exists for and "as
    # Fig. 1c" the words that tie the left one to the figure a reader arrives from.
    def val_head(right_in, label):
        ftext(fig, x0 + right_in, y0 + E_HEAD_DY, label, ha="right", color=GREY["text"])
        return x0 + right_in - text_w(fig, label)

    h_g1 = val_head(e_g1_r, E_HEAD_FIG1C)
    h_g0 = val_head(e_g0_r, E_HEAD_STORED)
    assert h_g1 > px + pw, \
        "panel e: the value columns' headers reach back over the plot they do not label"
    assert h_g0 - (x0 + e_g1_r) > 0.05, \
        "panel e: the stored header has reached the column on its left"
    assert h_g1 - key_end > 0.10, \
        f"panel e: the key ends {h_g1 - key_end:.3f} in from the first value header; the " \
        "key and the column headers read as one run"
    # The connector must stay visible past BOTH its dots, or the row reads as two dots
    # rather than as one design read two ways. Panel a's floor, on panel e's ruler.
    vis_mm = shift_lo * in_gap * MM_PER_IN - HUM_MS / 72.0 * MM_PER_IN
    assert vis_mm >= BAR_VIS_MIN_MM, \
        f"panel e: the shortest connector shows {vis_mm:.2f} mm past its two dots"

    # WHAT T AND B ARE is a definition, and it goes to the caption with the definition of
    # "contaminated". Set under the axis it was a 98 mm sentence along the page's bottom
    # edge, the longest of the four the plate carried and the one furthest from anything
    # it explains; the two letters are spelled in this panel's title and key, 60 mm above
    # it. `main` prints it for the caption, where Figure 1c already sends the same counts.


def check_contamination_totals(D):
    """Panel a's printed column must reconcile with the file, for the legend to quote it.

    There is NO PAGE FOOTER. The sentence that was one sat at the foot of the whole figure,
    150 mm below the panel it describes and 2.2 mm under panel e's axis label, so by
    proximity it read as a note on panel e, which is the only panel on the page about
    sequence design rather than reviewer marks. Two of its three numbers restated the total
    printed under panel a's own column. What is left of it is three words under that column
    ("included in the bars") and one line `main` prints for the legend.
    """
    con = D["con"]
    assert D["printed_contam"] == con["total_judged"], \
        f"panel a printed {D['printed_contam']} contaminated marks, the data say " \
        f"{con['total_judged']}"
    assert D["printed_judged_n"] == con["total_judged_n"], \
        f"panel a's denominators sum to {D['printed_judged_n']}, the data say " \
        f"{con['total_judged_n']}"


def main():
    D = load()
    fig = plt.figure(figsize=(W, H))
    ov = inch_axes(fig)
    panel_a(fig, ov, D)
    panel_b(fig, ov, D)
    panel_c(fig, ov, D)
    panel_d(fig, ov, D)
    panel_e(fig, ov, D)
    check_contamination_totals(D)
    out = save_all(fig, OUT)
    plt.close(fig)
    print(f"  {W:.3f} x {H:.3f} in")
    print(f"  emphasis  navy L*={lstar(NAVY):.1f}  quiet bar L*={lstar(QUIET_BAR):.1f}  "
          f"grey number L*={lstar(GREY['text']):.1f}  context dot L*={lstar(CTX_DOT):.1f}")
    print("  mark L*   " + "  ".join(f"{k}={lstar(MARK_COLOUR[k]):.0f}" for k in MARK_KEY))
    print(f"  widest tier  {D['widest']} at {D['dev'][D['widest']]:+.4f} "
          f"on {D['tiers'][D['widest']]['n_traces']} traces and "
          f"{D['tiers'][D['widest']]['judged']} marks")
    print("  low traces   " + "  ".join(
        f"{k}={D['traces'][k][0]:.3f} on {D['traces'][k][2]}" for k in D["low"]))
    print(f"  thinnest panel d segment  {D['thinnest']} mark, drawn true at "
          f"{D['d_thin_mm']:.2f} mm")
    print(f"  contaminated  {D['con']['total_all']} total, "
          f"{D['con']['total_judged']} judged, over {D['con']['total_judged_n']:,} judged marks")
    # WHAT THE WORD MEANS. The plate says where the contaminated marks are, under the
    # panel that draws them; it does not define "contaminated", because a definition is
    # caption work and the four definitions the plate carried were 59 words along its
    # bottom edge. This is the first of the three the caption now owes.
    print(f"  LEGEND: a mark is contaminated when a rubric hint named the run. "
          f"{D['con']['total_all']} of the {D['con']['n_marks']:,} simulated marks carry "
          f"such a hint ({D['con']['pairs']} run-item pairs × {D['con']['personas']} "
          f"personas), of which {D['con']['total_judged']} are judged; panel a's rates "
          "include them, "
          "panels b, c and d draw human marks only, and panel e draws no reviewer marks "
          "at all")
    # The half of the contamination story the panel has no width for: the flag is a column
    # of the simulated file, and the same hinted pairs sit in the human one unflagged.
    print(f"  LEGEND: the contamination flag exists only on the simulated marks; the same "
          f"{D['con']['pairs']} run-item pairs carry {D['hum_hinted']} of the "
          f"{D['hum_marks']:,} human marks ({D['hum_hinted_judged']} judged) and the human "
          "file flags none of them, so panels b, c and d draw them with the rest")
    # Panel b's dot area, which its header no longer promises: the channel resolves one
    # comparison, the title's, and the count is printed in the column beside it.
    print("  LEGEND: in panel b the dot area is the tier's human n, the count printed "
          "beside it; the tier the title names rests on the fewest marks of the nine and "
          "is drawn as the smallest dot")
    # Why panel b's tier rate is not the mean of panel c's dots. The triangles that used
    # to assert the opposite are gone, so this is the whole reconciliation.
    sp = D["spread"]
    n_tr = D["tiers"][sp]["n_traces"]
    mean_tr = sum(D["traces"][k][0] for k in D["traces"] if D["traces"][k][1] == sp) / n_tr
    print(f"  LEGEND: a tier rate is pooled over the tier's marks, so it is not the mean "
          f"of its traces' rates: tier {sp} pools to {D['tiers'][sp]['rate']:.3f} in "
          f"panel b while its {n_tr} traces in panel c average {mean_tr:.3f}, and the two "
          "the panel names print their own denominators")
    E = D["noto"]
    print("  eps = 0      " + "  ".join(f"{d['name']} {d['g0']:.3f}" for d in E["rows"]))
    print(f"  duplicate    {E['dup'][0]} and {E['dup'][1]} are one sequence")
    # The traceability sentence the panel exists for, for the legend to quote: which
    # convention the stored files carry, and how many molecules the six rows are.
    print(f"  LEGEND: panel e prints BOTH conventions for all {len(E['rows'])} notochord "
          f"rows: {EPS1_NAME} as Fig. 1c plots it, on the dark dot, and the stored "
          f"{EPS0_NAME} that every stored notochord artifact carries, on the pale one; "
          f"{E['n_distinct']} of the {len(E['rows'])} rows are distinct sequences, because "
          f"{E['dup'][0]} and {E['dup'][1]} are byte-identical")
    print(f"  LEGEND: the lead over {E['runner']} is {E['lead0']:.4f} at eps = 0 and "
          f"{E['lead1']:.4f} at eps = {EPS_FIG1C}; the ranking of the five distinct "
          "molecules is the same at both")
    # The second of the three definitions the plate sends to the caption.
    print(f"  LEGEND: in panel e, {E_TB_NOTE}")
    # For the legend: the control panel a no longer draws.
    print(f"  LEGEND: dropping the {D['con']['total_judged']} contaminated judged marks "
          f"moves the three gaps by at most {D['clean_shift']:.3f} "
          "(" + ", ".join(f"{c} {abs(D['gap_clean'][c] - D['gap'][c]):.4f}"
                          for c in sorted(D["lenient"])) + ")")
    print("  wrote " + "  ".join(str(p) for p in out.values()))


if __name__ == "__main__":
    main()
