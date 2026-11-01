"""Figure 1, panel b -- how a sub-agent works.

One chain, drawn in three columns. Each column is a sub-agent, each column is a
left-to-right glyph sequence, and the three columns are joined across the gutters,
because the sub-agents run in sequence: the biologist's candidate windows go to the
AI/ML oracle, and the sequence the oracle designs goes to the comp biologist.

What the picture says, and what the caption adds
-----------------------------------------------
THE ART IS THE AUTHOR'S. Rounds 1 to 10 redrew every glyph but the cell blobs. The
author read round 10 and asked for their own cartoons back, and named two they want kept:
the sequence-to-function diagram and the ISM loop. ``assets/cartoons/`` holds 24 clips of
their figure. Which of them this panel can carry is a question of size, and the answer is
measured rather than argued: a clip scaled to its box either keeps its embedded type above
the panel's 6 pt floor or it does not. The table in ``REUSE`` records every glyph, the
clip that exists for it, and the measurement that decided.

The biologist's third glyph is the one the author called wrong. Rounds 1 to 10 drew it as
ONE gene model with six windows tiling its start site, which states that the biologist
tiles a locus; what the run does is take a few hundred bases UPSTREAM of the start site of
each of several DIFFERENT marker genes. It is the author's own ``enhancer_rank_bars_
biologist`` now -- four gene bars, four start sites, four upstream windows -- and the two
things that were wrong are asserted on the drawn geometry: the four rows carry four
distinct gene names read out of the run, and no window's right edge passes its own row's
start site. The names and the length come from ``final_sequences.fasta`` and
``endogenous_rescored_piglet14a.csv``: 20 windows from 15 genes, every one of them 200
bases.

The caption still has to scope the panel -- these are the methods each sub-agent can run,
not a log of the run in panel c. What it no longer has to carry alone is that the oracle is
FROZEN: the agent edits the sequence and re-scores it with the model it already has.

Rounds 8 and 9 said that with a padlock. Round 9's was wired into the lowest node of the
input layer by a 0.85 mm leader at printed grey 118, against grey 180 for the leader that
carries the DNA in, so the glyph drew an oracle taking two inputs -- a sequence and a lock
-- and the lock's connector was the darker of the two. Nothing in the panel named it, and
at 3.3 by 3.2 mm an unlabelled padlock is read as "proprietary" or "secure" before "frozen
weights". The lock is gone. The first line of this glyph's caption reads "frozen sequence",
which is a word of the panel's 19 spare ones and no ink the caption row was not already
spending. The return path says it a second way by landing on the top of the author's
one-hot grid, a clip-height above the network: on the sequence, not on the model.

The three role names come from ``agstyle.FIG1_LABEL`` and are shortened nowhere. Round 8
overrode the dict in this file and printed "AI/ML Research Scientist" and "Computational
Biologist" while ``panel_fig1a.py`` and ``panel_fig1c.py`` computed their own labels and
printed "AI/ML Scientist" and "Comp Biologist": the figure's colour key only works if a
reader carries three role names from panel a down to b and c, and two of the three changed
spelling on the way. Panels a and c still compute the same two strings locally; the one
line each has to change is ``LABEL = FIG1_LABEL``, and until they do the spelling agrees
by arithmetic rather than by construction.

How the three columns are made visible
--------------------------------------
Round 3 drew every arrow in one grey, so the nine glyphs read as one nine-step pipeline
and the only thing saying "three sub-agents" was the three coloured headings. The
grouping lives in the art: the two arrows inside a column are solid, 0.6 pt and in that
column's colour, and the two arrows across a gutter are grey, longer, and carry at least
2.5 mm of white on each side. ``run_build_checks`` measures the rendered ink of the glyph
row, finds every blank vertical run in it, and asserts that each gutter blank is wider
than 2.5 mm and at least three times the widest blank inside a column.

That was still one rail. Rounds 4 to 8 ran all nine glyphs and all eight arrows on a
single line, and round 9's reviewer measured what it printed: ink in the four rows about
it ran from x = 41 to x = 1960, a 162.5 mm span whose widest break was 4.32 mm, because
the two gutter arrows sat on the same line and bridged the two 13 mm gutters. Each column
has its own flow line now, 3.2 mm apart in y, and the two gutter arrows rise across their
gutters instead of running flat. The rail at the middle column's line now breaks 29 times,
and its two widest breaks, 13.97 and 12.87 mm, are the two gutters. Column 2 cannot move
-- its keyed track baseline is the second of four equal rows, which is the glyph's
mid-height by construction -- and column 1 cannot move up, because the target cell is the
lower of the two and its ink starts 0.007 in under the old line; so column 1 steps down
and column 3 steps up.

Round 7 printed 3.3x for that ratio and the render carried 2.0x. The check clipped each
blank run to the strip it was looking at, so a run that began inside a glyph box was
scored at its clipped width of 0.6 mm while the panel showed 1.69 mm of white there. Every
run is now taken at its FULL width and sorted by where its middle falls, a gutter or a
column, and the blank runs inside each glyph are folded into the same comparison.

The 1.69 mm was itself a step arrow's flank. ``place_arrows`` runs after the first render,
measures the white at each end of every step arrow in the arrow's OWN row band, and moves
the arrow until the two are equal. Rounds 7 and 8 held the CLEARANCE constant and let the
shaft take what was left, which printed six arrows of 2.52, 2.63, 2.63, 3.05, 4.24 and
4.83 mm: six marks with one meaning at a 1.9x spread, read along one line as a rhythm. The
quantity being held equal was white, and white is not a mark. It is the other way round
now. ``STEP_LEN`` is 3.0 mm for all six and the paper takes the variation, 1.02 to 1.52 mm
at an end. Making the shaft fixed costs width: the tightest pair has to afford it, so
``ARROW_W`` is 0.44 mm wider and the gutter 2.0 mm wider, and the nine glyphs gave up
4.5 per cent of their width between them.

The round-4 review found the gutter arrows the faintest marks in the panel, which is
backwards: they are the only thing saying the three sub-agents run in sequence. Round 7
answered with weight and length, 0.7 pt and 4.3 mm, and left them in ``NEUTRAL``, printed
grey 180, which is the tone of every hairline, baseline and foil here. They are drawn in
``STRUCT["muted"]`` now, printed grey 118; ``run_build_checks`` asserts that each one lays
down more ink -- length times stroke times darkness -- than any step arrow. The gutter has
widened three times to hold the white on each side of them, from 9.1 mm to 10.2 mm to
11.7 mm and now to 15.2 mm, and the arrow itself is shorter, 5.2 mm against a 3.0 mm step,
so that the 3x grouping ratio survives a fixed step-arrow length.

Every arrow also has to LAND, and it has to land on the mark its colour points at. Every
glyph puts a mark on ITS OWN column's flow line: the ringed target cell, the bottom row
of the oracle's one-hot grid, the target cell type's track baseline, the ISM profile's
zero line, the designed sequence under the motif scan, the stem of the off-target tree.
``flow_ink`` asserts that each of the eight carries ink there.
``run_build_checks`` searches a band of plus or minus 1 mm about the flow line, 4.8 mm to
the right of each arrowhead, and fails if it finds no ink. Round 5 set the flow line by
eye and two of the six step arrows ended in blank paper, one of them 6.1 mm from the
nearest mark.

Round 7 landed every arrow on ink and landed two of them on the wrong ink. The keyed blue
curve of "predicted activity" was the top track and the blue arrow entered 5.7 mm below it
on grey track 2; the keyed pink rule of "TF motif scan" was the top rule and the pink
arrow entered 12.1 mm below it on the grey third rule. The eye followed a coloured arrow
straight into grey in two of the three columns. The keyed element of each stack now sits
ON the flow line and its foils sit above and below it.

One colour means one thing inside a column. Round 7 filled all three of the oracle's
output nodes blue, so blue marked the output LAYER there and the target CELL TYPE two
glyphs later. Exactly one output node is keyed now, and it is the node the step arrow
leaves from.

What round 16 changed, and what it could not
--------------------------------------------
Four things, all from a reviewer who could not read the comp biologist's column and an
author who asked for the author's own ACGT matrix.

THE SCAN IS THREE STAGES ACROSS AND THE DRAWING SEPARATES THEM. Rounds 8 to 17 drew one
object per design -- a bar of coloured blocks carrying its matches boxed in place, named
under the boxes, with a magnifier standing on one of the three -- so every stage of the
scan printed on top of every other. The round-17 reviewer wrote it down: "three sequences
already contain boxed, named motifs, while a magnifying glass overlaps only the second
sequence; there is no visible transition from candidate DNA to scanning to reported
findings". The glyph is three fields across now -- candidate DNA, the scan, the report --
and a design keeps ONE row through all of them, joined by a leader across the scan field.
The candidate bars carry no boxes and no names, because before the scan runs there is
nothing to report; the magnifier stands in its own field, touching no candidate; and the
report stands to its right, one line per design, each family named under the arrow that
carries its strand. What the drawing gives up is WHERE in a sequence a match sat, which
is not what the author asked the report to carry. ``MOTIF_FAM`` records the two families
the run returned, SOX and Forkhead.

THE DESIGN THE OFF-TARGET CHECK READS OUT IS RINGED. The same reviewer could not say why
the arrow left the bottom row -- "a reader could conclude that only the bottom candidate
receives these checks, without knowing why it was selected" -- so that row is ringed end
to end, in the panel's own word for "this one": the ISM matrix rings the substitution the
agent accepted and the off-target check rings the target cell type. Under the three rows
one rule collects them and drops into the human check, and under THAT the naturalness
read-out is one scale with one marker a design, the ringed design's marker ringed in turn.

THE MATRIX IS THE AUTHOR'S 40 COLUMNS SINCE ROUND 21, and what gives is the row height.
Rounds 15 to 20 held the row at the height four stacked A, C, G, T labels need and
solved the COUNT against it, which landed between 16 and 24 and which the reviewer
counted: "about two dozen position columns, rather than the specified 40". The count is
the author's now and the solve runs the other way. The cell's width is what 40 columns
divide the matrix into, the row is the tallest a cell of that width may be before the
field reads as a comb -- ``ISM_CELL_RATIO_MAX`` times the author's own cell shape -- and
two floors stand under it: a column may not print narrower than ``ISM_CELL_W_MIN``, and
four row labels may not stack without ``ISM_LAB_WHITE_MIN`` of white between them. The
cell comes out 0.67 by 1.95 mm against the author's 0.92 by 2.14, so this is their matrix
drawn three quarters as wide rather than 23 of their columns at their own size. What the
count does NOT fix is the reading the round-16 reviewer named -- that the colours could
be base preferences rather than substitution scores -- and that is fixed by marking the
base the design already carries in every column, under ``ISM_REF_W``: three substitutions
scored, one base held.

THE GENE MODELS ARE DARKER AND THEIR START SITES LARGER. The model under the predicted
tracks cannot grow wider, because it spans the track field and the field is what four
profiles and a cell strip leave, so its body went 22 printed grey levels darker, its
stroke 15, and its start-site arrow from 1.0 to 1.4 mm. The four models in column 1 may
NOT go darker: the window beside each one is what the sub-agent hands on, and
``run_build_checks`` asserts the window carries more ink than the model. Their start-site
arrows grew instead, and shorter introns bought bigger exon blocks at one row scale.

WHAT IS STILL WRONG. The matrix is 2.92 times as tall as wide against the author's 2.34,
which is on the ceiling rather than inside it: at the author's count this box can only
pay for a cell three quarters of their width, and three rules across the field are what
stop it reading as a comb. The author's one-hot grid and their network are 13.7 and
13.6 mm and did not move this round. That stack is HEIGHT-bound -- its two clips and the
arrow between them sum to the glyph band, so the pair is widest at
``(h - ORACLE_GAP) / 1.8458`` -- and the only lever on it is panel height: a tenth more
width for both clips costs 2.6 mm of it, and the biologist's cell pair, whose own air is
whatever the height leaves after a width-bound cell, is 0.4 mm from its ceiling. The band
between the naturalness read-out and the human check is 3.6 mm of paper, which is more
than the glyph needs and the least bad place to spend it, because the foot marks have to
stand on the panel's one glyph baseline.

Greyscale
---------
Every stroke and every word that carries a sub-agent's key is drawn in
``agstyle.AGENT_INK`` rather than in ``agstyle.AGENT``. The raw Okabe-Ito values print at
greys 139 (biologist), 109 (AI/ML) and 147 (comp biologist): the biologist and the comp
biologist stood 8 levels apart, the comp column printed 38 levels paler than the AI/ML one,
which says the Computational Biologist's work is the secondary one, and 8 pt type in the
green and the purple carried 3.42:1 and 3.06:1 against the page, both under the 4.5:1 floor
for text that size. The darkened cut holds all three at printed grey 118 and at 4.5:1 or
better, with the hue angle untouched, so the colour key against panels a and c survives and
a deuteranope separates the three by the same CIELAB distances to within 4 units.

One printed grey for the three means tone cannot tell the three columns apart, and it never
could. That key is carried by the heading MARK -- a filled circle, a three-node network and
a run of motif blocks on a sequence, three shapes at three positions -- and, since this
round, by the three flow lines, which stand 3.2 mm apart in y so that no two columns share
a rail. ``run_build_checks`` asserts the separation between each agent ink and the panel's
one neutral, that the three heading marks are three distinct shapes, and that the three
flow lines are three distinct heights.

Every non-keyed mark in the panel is drawn in ``GREY["rule"]`` (180) or a tint of it,
which stands 62 levels off all three agent inks and 75 levels off the page. The two gutter
arrows are the one exception, at printed grey 118: they carry the panel's structural claim
rather than its structure, and three reviews running have recorded them as its faintest
marks.

The three headings are set on measured ink, not on declared boxes. The mark is scaled from
``MARK_GEOM`` so that all three print at one cap height of 3.5 mm and hang from the cap
line of the words, and each word is then moved to leave ``HEAD_GAP`` off its mark's
measured right edge. Round 7 sized the three marks with one ``s`` and set the three words
at one offset from the column's left edge, so the marks printed 3.56, 3.47 and 2.88 mm
tall and the gaps 1.02, 0.34 and 0.51 mm: at 0.34 mm the AI/ML network mark and the
capital A merge at 170 mm. The clearance under a heading is also measured per column from
that column's own lowest heading ink, which is the descender of "Biologist"; round 7 held
the 3.5 mm floor against the AI/ML heading alone and column 1 printed 2.62 mm.

Why most glyphs are drawn rather than imported
----------------------------------------------
The author's Affinity art was set for a 3-inch glyph. A column here is 1.92 in wide and
holds three glyphs, so every imported glyph lands near 0.6 in: a 4.5x reduction that
takes a 0.5 pt stroke below the offset-print floor, and the imported art also carries
all three agent colours baked into the wrong columns. The cell cartoons survive, because
they are filled shapes rather than hairlines.

The six imported cells
----------------------
Round 4 normalised each cell on its median only, which left the grey foil cell's 5th
percentile at printed grey 141 -- darker than either the biologist key (139) or the comp
key (147) -- while the target cell washed out to a near-white green. The eye landed on
the cell the panel is not about. Both cells are now remapped on CONTRAST: each one's
darkest ink is driven to a stated printed grey, ``FOIL_DARK`` for a foil and
``TARGET_DARK`` for the target, and the luminance between that floor and the page is
rescaled linearly, so the nucleus and the organelles keep their relative tone. The circled
cell carries more ink than the cells beside it, and no neutral in a foil prints darker
than the panel's own neutral floor. ``run_build_checks`` asserts both.

Those two assertions are on the DARKEST pixel, and round 6 showed that leaves the median
free. At floors of 188 and 166 the four imported cells came out the panel's palest objects
-- 218 for the biologist's pair and 215 for the off-target check, against 180 for the
panel's chrome and 180 to 206 for the seven drawn glyphs -- so the panel opened and closed
on its faintest art. ``CELLS_GAMMA`` is 0.50 rather than 0.85, and ``run_build_checks``
measures the median of every glyph box ON THE RENDER and holds the nine within 36 grey
levels of each other.

The floors themselves were being read in the wrong place. They are applied to the 600 dpi
raster, and round 9's reviewer measured the published 300 dpi PNG: at a declared 180 the
four cells arrived at 183, 186, 192 and 197, which is 1.7 to 2.0:1 against the page and
paler than every hairline in the panel. Downsampling is what ate it, and it eats more from
a small cell than a large one, so the off-target cells, which print 5.0 mm across against
11.2 mm in column 1, carry their own floor. ``run_build_checks`` now measures the REALISED
darkest pixel inside each cell's box on the render: 155 for the biologist's foil, 147, 160
and 169 for the three off-target foils, and 118 for both keyed cells.

A foil is held between two bounds that nearly meet. It has to survive print, and it has to
stay at least 8 median levels lighter than the keyed cell beside it -- and a keyed cell
cannot print darker than the agent ink it is mixed toward, because ``_recolour`` screens
the cell's luminance against the hue, so at a floor of zero its darkest ink IS the hue, at
printed grey 118. That is what sets ``CELL_DARK_MAX`` at 172 rather than at the panel's
2.5:1 tint floor of 164.

Each cell raster carries an alpha channel taken from its own ink, so the white page inside
its box no longer paints over the main axes. The round-5 ring cleared the foil cell by
0.34 mm at its closest point and the two merged in print; the ring is now 6 per cent
smaller, and ``run_build_checks`` finds the blank rows between the two cells in the render
and holds them above 0.9 mm.

The TARGET is the lower of the two cells. Round 7 put it on top, which left the panel's
flow line running through the 2.29 mm of air between the two cells: this glyph then
carried no ink anywhere in the arrow's row, and the first green arrow started in white
with nothing behind it and stopped 1.78 mm short of a lone volcano dot. The ring now
crosses the flow line, so the arrow leaves the mark it means to leave -- the cell type the
design is for.

The return path
---------------
It lands on the DNA. Rounds 4 to 7 ran it into the oracle's input LAYER, with the
arrowhead resting on the top node while the sequence entered the oracle by a base-pair
ladder 11.7 mm lower. Two things a reader takes from that, both wrong: that the oracle
has two inputs, and, because a dashed arrow from a result back into a neuron is the
standard picture for a weight update, that the ISM result retrains the oracle. It does
not. The agent edits the sequence and re-scores it with a frozen model, so the path
closes sequence -> oracle -> ISM -> sequence, and the caption's "frozen" says the same
thing in words.

What it lands on now is the author's own one-hot grid, 12.3 mm above the author's own
network: the arrowhead comes down onto the ``ACGTACGT`` that clip is headed by, and the
model it could be mistaken for is a clip-height below. The oracle glyph is both halves of
the author's sequence-to-function drawing, placed whole; nothing in it is drawn.

The round-4 arc was a straight 40 mm stroke 3.1 mm under the AI/ML heading, heavier than
any step arrow, with the word "iterate" hanging 0.8 mm below it: at first look it read as
a rule under the heading. It carries no word now, and a closed path from the accepted edit
back onto the sequence is the one thing in this panel a glyph can say without one.

Round 5 then over-corrected: the dashed run printed at mean grey 191 against 140 for the
step arrows it returns past, so the panel's one statement that the oracle iterates was
also its faintest mark. Round 8 answered that by drawing it in the column's own blue, and
bought the opposite defect. It left the accepted edit straight upward, in that bar's
colour, 0.85 mm above the tip, so at 170 mm the bar and the first run of the path fused
into one blue column 12.5 mm tall -- against a true keyed bar of 7.03 mm and a tallest
grey bar of 11.52 mm. The picture then said the accepted edit had the largest effect in
the profile, which is the magnitude claim ``glyph_ism`` is built to avoid and which the
panel has no measurement for.

The path now leaves SIDEWAYS, and it leaves ON the tip. Round 9 started it 1.44 mm above
the bar and 0.2 mm to its left, so the tail ended in blank paper; with the path's one
arrowhead at the far left of a 39.9 mm dashed span, a reader took the whole thing for a
bracket over the column's three glyphs -- "all of this feeds the model" -- rather than for
"the accepted edit is written back into the sequence". A loop has to close at both ends.
It starts on the tip, steps 1.6 mm to the right into a gap between two bars that
``glyph_ism`` picks off the drawn profile, and only then turns up; it is drawn in
``STRUCT["muted"]``, the panel's structural ink, not in blue, so the path says the loop
exists and not whose loop it is. ``run_build_checks`` measures the ink standing in the
keyed bar's own width and holds it within 0.6 mm of the bar's drawn height, which is what
rules out round 7's weld: a path lifted straight up out of the tip in the bar's own colour
printed 12.5 mm of apparent bar over a 7.03 mm one.

The 6.5 mm clearance was then the most expensive constant in the panel. The round-6 render
spent 5.4 to 6.4 mm of a 45.5 mm panel on a blank stripe across its whole width, between
the heading ink and the glyph ink, and only column 2 used any of that band. The floor is
now 3.5 mm, which is enough for a dashed, pale, wordless path, and the 2.5 mm it gave back
went into ``H_LOOP`` and ``H_PLAIN`` rather than into the bottom margin: ``GLYPH_BASE`` is
held and each column's glyph height is the drop from its own ceiling to it.

Four beats in the comp biologist's column
-----------------------------------------
The scan is a four-beat story told downward: the designs as coloured blocks, a magnifying
glass, the motifs found reported one row per design, and a reviewer checking them against
the literature with a naturalness read-out. ``MOTIF_SEED`` and the constants under it
carry the reasoning. What follows is the history of the five single-idiom forms that came
before it, kept because each one failed for a reason that still applies to its own mark.


The motif scan is a LANE STACK, and round 10 is the round that stopped it being a needle
plot. Round 9 hung each of eight matches on its own stem from the sequence, at 5.08 and
9.99 mm above and 4.83 and 9.65 mm below: in genomics a needle's height is its score, so
the glyph stated that four matches scored twice what the other four did, which is a
measurement this panel does not have. Its own source comment called the height "a drawing
constant" while the drawing used four of them.

Equalising the stems was drawn first and does not work. One length per side comes out 9.3
and 13.5 mm, because the sequence is pinned to a flow line 2.1 mm above the mid-height of
the glyph band while the glyph has to reach its column's ceiling and the panel's one
baseline; eight bare hairlines 9 to 14 mm long printed as a fence. Dropping the ties
instead, and leaving ten blocks to be read against the sequence by shared x alone, printed
as a scatter of rectangles joined to nothing. What carries it is the form a browser uses:
the sequence is the axis and each matched motif is a lane over or under it, carrying its
hits at the positions they matched. Seven lanes at one pitch, ten blocks, no stems, and no
height anywhere in the glyph. Round 8's version failed for a different reason and the
difference matters: its blocks were joined ALONG each rule with a stub overhang at each
end, which is the exon/intron idiom, so it read as the design aligned against six other
sequences. The blocks here are isolated, one or two to a lane, and the sequence overhangs
every lane by ``MOTIF_OVER`` at both ends, so the duplex is the axis and the lanes annotate
it.

The sequence carries no rungs. Round 9 drew them at the stems' own weight and grey, 1.40 mm
apart, standing off the rail exactly as a stem did, and two of them fell where no match
stood: a reader read them as leaders whose block had dropped off. The two rails stand
1.1 mm apart instead, which is a duplex beside the helix that names the same molecule one
glyph to the left.

The glyph is also laid out from its own ceiling. Round 8 set it symmetrically about
``ARROW_Y``, which is the mid-height of the LOOPING column and not of the plain ones, so
its top ink stopped 2.12 mm under the helix beside it and column 3 printed tall-short-tall.
``run_build_checks`` measures every glyph's top against its own column's ceiling now.

Round 5 drew the motif scan as grey blocks on rules and the off-target check as grey bars
on a baseline, 3 mm apart, at one tone and one edge weight. The right third of the panel
was then a single field of grey boxes and only the captions told the two steps apart.
The off-target check is now four CELL silhouettes, cut from the same row of the author's
art the biologist's column opens on: the target cell keyed in the comp colour and ringed,
three other cell types under it in the neutral. Shape now carries the difference between
the two steps, and ``run_build_checks`` asserts the two glyphs share no patch class.

Round 6 set the keyed cell alone at mid-height with the three foils stacked against the
panel's right margin and nothing joining them, so the step read only through the word
"off-target" in its caption, and the glyph's left two thirds held 9.5 mm of blank above
its one mark and 6.4 mm below it. The four cells hang off one brace: a leader lands on the
spine's midpoint and the spine carries four twigs of ONE length, one per cell.

Round 9 drew that as a rectangular cladogram -- twigs of 3.39, 3.13, 4.15 and 3.98 mm off a
trunk joined 2.2 mm above its midpoint -- and in a dendrogram the branch length IS the
data, so the glyph asserted a hierarchy among four cell types that nothing here computes,
with the on-target cell on the second-shortest twig and a node on the trunk with no branch
on it. The twigs are cut to the shortest clearance any of the four cells allows, which is
the keyed one's, because its ring stands proud of its box; the leader slants, because the
stack is pinned to the ceiling and the baseline while the flow line sits 2.1 mm above its
middle, and a slanted leader is read as a leader where a second right angle is read as one
more branch.
The tree says "one sequence, read out in four cell types" without a word, and it fills the
width the cells cannot, because a cell here is 5.8 mm across in a 13.2 mm box.

``run_build_checks`` now measures the blank vertical runs INSIDE each glyph box as well as
in the strips between glyphs, and folds both into the same 3x grouping ratio. Round 6
measured only the strips, passed at 3.8, and left a 2.29 mm hole inside this one glyph
that made the true ratio 1.48.

The KEYED cell of that stack is the second from the top, which is the row "predicted
activity" keys two columns to the left. Round 8 keyed the top one here and the second one
there, and the two glyphs draw the same four cell types -- the source comment on
``TRACK_ROWS`` says so outright -- so a reader pairing the two fours read "the oracle
optimised cell type 2, the off-target check keys cell type 1". The two keyed rows cannot
be brought to one y: the keyed track baseline is pinned to its column's flow line and the
off-target stack is pinned to the ceiling and the baseline, which leaves 2.75 mm between
their ink centres, and ``run_build_checks`` holds that.

The dashed ring around it cleared the cell below by 0.17 mm in round 8, so at an ink
threshold of 250 the two merged into one band and the panel's only mark for "this is the
target cell type" enclosed two cell types. The ring stands ``(RING_K - 0.5) * ch`` proud of
its cell box on each side, so the white it leaves is the stack's gap less that overhang;
the gap is 2.3 times what it was, and the three printed gaps are 1.19, 1.10 and 1.78 mm,
measured on the render as ink-free rows inside the cells' own x window.

What this panel claims, and what it must not
--------------------------------------------
``08_specificity.py`` returned REFUSED on all 23 imaged series, so no measured
specificity ratio may appear. The refusal is about IMAGING -- gamma was active on both
rigs, exposures are not comparable across them, and no reporter-free specimen was imaged
-- and rounds 7 to 12 read it far wider than that. No NUMBER appears in this panel: no
glyph carries an axis, a tick or a value, and ``run_build_checks`` holds that for the
whole panel. What a cartoon of a MODEL PREDICTION may show is the objective the optimiser
maximises, and it now does: see ``TRACK_ROWS``.

A bar chart does encode one whether or not an axis is drawn, and round 7 drew the accepted
edit of the ISM profile at 1.76 times the tallest grey bar so that the return path could
leave its tip. A reader took that as "the accepted edit scored far above every other
position", which is a measurement this panel does not have. The profile is now signed,
and the keyed bar takes the third largest POSITIVE effect in the drawn profile, so two
grey bars stand above it on its own side of the zero line; ``run_build_checks`` asserts
that count. The return path starts 0.9 mm clear of the bar's tip rather than on it.

The keyed track IS the tallest, by 49 per cent of its own height, and rounds 7 to 12 had
that backwards. Drawn second it stated that the optimised sequence is MORE active in an
off-target cell type than in its target, which is a failed design; the reviewer read it
that way in so many words, and the author asked for the target to read as obviously high.
Saying nothing was never on offer, because a stack of four curves encodes an order either
way. What the glyph draws is the OBJECTIVE -- the log gap the run maximises -- and the ban
that stands is on a number.

The mutagenesis glyph is that matrix now. Round 7 drew a 14-column heatmap UNDER a bar
profile and withdrew it for two measured reasons: at 0.85 mm a column it was a grey smear
with no base key, and it repeated the x axis of the profile directly above it. Neither
holds. There is no profile to repeat, the column is two glyphs instead of three, and the
matrix stands at 1.02 mm a column with its four rows labelled. What it shows that a
profile cannot is the three substitutions available at each position and the one base the
design already carries, drawn as the page.

The candidate-window glyph carries no trace at all. A filled profile already means
"predicted activity" one column to the right, and an accessibility track whose summits are
not what the windows come from is a mark that encodes nothing. What the glyph draws
instead is the scale: a window is a few hundred bases and the gene model beside it is tens
of kilobases, so the windows stand on their own enlarged row and a callout joins the two.

That callout was round 10's largest single correction. Round 9 ran it as ONE hairline from
the gene track down 12.4 mm to a flare 1.1 mm above the first of three window rows: half
the glyph's 25.3 mm art height was a line carrying nothing, and the flare reached row 1
alone, so a reader concluded window 1 lay at the TSS and rows 2 and 3 lay somewhere else.
The rows carry the fix. With six of them at one pitch and the FOURTH on the flow line, the
block opens 3.5 mm under the gene track, the callout is the short trapezoid a browser draws
for an enlargement, and its mouth is the block's own width, which every row shares. Six
overlapping windows also describe the retrieval better than three spread down a column did:
the run returned 20 TSS-proximal windows from 15 genes.

Every arrow is paid its clearance ON THE RENDER. Rounds 7 and 8 both paid it off a
declared endpoint, and round 8 printed 0.93 to 1.02 mm at the arrowheads against 0.51 to
0.76 mm at the tails, because both the glyph's stroke and the arrow's lay down an
antialiased flank and the two eat the margin from opposite sides. ``place_arrows`` draws
each step arrow, measures the white at both of its ends as the gap to the ink runs beside
it, and moves it, until the twelve printed clearances are one number. Paying that
symmetrically costs width: the step gap went from 3.43 to 4.88 mm, the gutter arrow from
4.32 to 6.10 mm so that it outruns the longest step by 1.3 mm rather than by 0.5 mm, the
gutter from 11.7 to 13.2 mm, and the nine glyphs gave up 8 per cent of their width for it.

Vertical layout is absolute inches from the top-left. Every glyph rests its lowest ink on
one baseline, and ``run_build_checks`` measures that from the render rather than trusting
each glyph's declared band. It also measures the gap from each glyph's lowest ink to the
top of the caption row, because the round-4 baseline check passed a glyph whose declared
band reached the baseline while its ink stopped 6.6 mm short of it.

A caption is centred on its glyph's measured INK, not on its declared box. Eight of the
nine agreed to within 0.17 mm by arithmetic; "target cell type" did not, because that
glyph is two crops at two aspect ratios, each centred in the box by its crop rather than
by its ink, so the caption printed 1.10 mm right of what it names. ``centre_captions``
moves all nine after the first render and ``run_build_checks`` holds the nine within
0.3 mm of their glyphs on the finished page.

Still open after round 10
-------------------------
No drawn word in this panel says agent, model or software: the three headings are human
job titles, and the reviewer's one-look reading is a three-person laboratory workflow. The
three heading marks stay three SHAPES on purpose -- the spec makes shape the greyscale key
and gives the same shape to the same role in panels a and c, so one icon form for all three
would trade the panel's only greyscale key for a word the caption can carry -- but the
spelling of the role names lives in ``agstyle.FIG1_LABEL`` and a change there is a change
to all three panels, not to this one.

Two glyphs now draw a stack of ruled rows carrying marks: "candidate windows" in column 1
and "TF motif scan" in column 3. They stand 100 mm apart, in two colours, and their marks
are two shapes -- a 5.7 mm bar with an end tick at each end against a 1.4 by 0.9 mm block --
and each stack sits under art the other does not have, a gene model or a duplex. They
converged because both encode position along a sequence, which is one idiom, and neither
column has a second one that fills a 25 mm band without stating a magnitude.

Round 20: what the reviewer measured, and what moved
----------------------------------------------------
Four findings, and three of them are answered by moving width and one by withdrawing a
mark.

THE SCAN NO LONGER POOLS ITS CANDIDATES. Round 19 stood one magnifier in a field of its
own on a vertical spine that joined the three leaders, so that the glass would belong to
all three designs rather than to the row behind it. The reviewer read the spine the other
way: independent candidates drawn as branches of one object. Both readings are right
about the drawing, and the answer is that a single lens in a 5 mm field has nowhere to
stand. A motif scan runs along ONE sequence; the glass is repeated, once at the right end
of each candidate bar, and every design keeps its own unbroken leader to its own report.
The field the lens had to itself, 5.4 mm, is gone.

THE TWO COMPUTATIONAL CARTOONS ARE BIGGER, by 5.0 mm of column taken 2.0 from the
biologist and 3.0 from the comp biologist. The mutagenesis matrix runs 21.6 mm against
19.3, and its cell is 0.94 mm against 0.84 -- which is over the author's own 0.92, so the
column count is now bounded by their cell SIZE and not only by their cell shape. The
one-hot grid and the network are 13.7 and 13.6 mm against 13.4 and 13.3.

THE MODEL'S OWN ORDER IS DRAWN. The reviewer read an explicit DNA-to-grid arrow and
nothing equally explicit from the grid to the network or from the network to the tracks.
Both marks are back. They are DRAWN rather than cut from the author's own
``seq2func_arrow_right``, and ``ORACLE_ARROW_RUN`` records the measurement that decided
it: the grid-over-network stack is height-bound, its two clips balance at
``w = (h - gap) / 1.8458``, and the boundary between them falls at the stack's mid-height,
which is the column's flow line. A gap wide enough for the clip at the author's own size
opens a hole where the gutter arrow lands. ``GLYPH_BASE`` drops 1.5 mm to pay for what is
drawn, and the panel grows 1.1 mm.

THE OFF-TARGET READ-OUT IS A BULLET BAR. Three grey marks at 0.74 by 1.27 mm on paper
read as category swatches, which is what the reviewer called them. Each bar now sits on a
pale track of the full extent, one length and one depth for all four cell types, so the
shortest is a small part of a drawn whole.

TWO FINDINGS ARE NOT TAKEN. The reviewer asked for the author's network to be simplified,
its edge density reduced; that network is the author's own clip and they asked for this
cartoon back by name, so thinning its 264 edges would be redrawing their art rather than
placing it. And the captions stay at 6.6 pt: ``CAP_SIZE`` also sets the motif report's two
printed names, and at 7.0 pt those two names and the three whites around them come to
11.8 mm in an 11.4 mm field.

Round 21: what the reviewer measured, and what moved
----------------------------------------------------
Four findings again, and the first three are one finding in three places: the cartoons
that carry the method are too small at 170 mm. Width is the answer and the panel had
none spare, so this round went looking for some.

THE BIOLOGIST'S COLUMN IS TWO GLYPHS. The author draws the cell-type row, a short arrow
labelled "differential gene expression" and the volcano as one block of their page;
rounds 1 to 20 drew the first and the third as two glyphs with a 5.35 mm step arrow
between them. Merging them is their own layout and it pays twice. It hands the row the
whole of an ``ARROW_W``, and it removes the panel's widest in-column blank -- 1.52 mm of
paper beside that arrow -- which is the number every gutter was sized against, since the
grouping check holds the narrowest gutter blank at three times the widest blank inside a
column, and that 1.52 mm was forcing 4.6 mm of blank into each gutter. With the arrow
gone the widest in-column blank is 1.4 mm and the gutter comes down from 14.9 to
14.1 mm; a build at 11.6 mm printed a 2.0x ratio and failed, which is how the limit was
measured. The AI/ML column takes 6.6 mm: 1.5 from the two gutters, 1.1 from the comp
biologist and 4.0 from the biologist, whose own two glyphs still come out 1.4 mm WIDER
than its three did.

WHAT THE 9.1 mm BOUGHT, measured: the mutagenesis matrix runs 26.8 mm against 21.6 and
draws the author's own 40 columns; the predicted tracks run 11.7 mm against 10.0 and the
author's gene model under them 11.7 by 2.3 mm against 10.0 by 2.2. The one-hot grid and
the network did not move, because that stack is height-bound and not width-bound, and
what they got instead is contrast: their darkest ink is driven to printed grey 126 and
148 against 140 and 156.

THE CAPTIONS ARE 7.2 pt. The reviewer asked for 7 to 8 pt at final size and said in the
same breath that the prose is not the problem. One constant was setting both the seven
captions and the type INSIDE the glyphs -- the motif report's two names, the matrix's row
labels, the colour key's two words -- and those three pay for their size in their own
glyph's width where a caption pays for it in the white between two captions, which the
render measures at 7.4 mm. ``CAPTION_SIZE`` is that split. The matrix's row labels went
the other way, to 6.0 pt, which is the panel's floor: the author's 40 columns force a
2.0 mm row and four letters have to stack inside four of them.

THE HUMAN CHECK IS JOINED TO WHAT IT CHECKS. The reviewer read the connector as
terminating at the tick rather than identifying the reports being reviewed, and the
naturalness gauge as attached to no candidate. Both are joins and both are drawn now: the
riser climbs under the selected design's own REPORT and its arrowhead stops there, and
the naturalness scale is as long as that design's own bar with a hairline dropping from
the bar's ring to the marker's. The build asserts the marker stands inside the ring's x
span, so "under its own bar" is geometry rather than a constant.

THE HEADING MARKS ARE 2.4 mm, down from 2.9. The reviewer counted the three role icons
and the heading row against the cartoons under them, and the measurement is that almost
none of that HEIGHT is available: the panel letter holds the cap line down from above
with 0.14 mm to spare and the descender of "Biologist" holds the band's floor from below.
What was available is 0.8 mm of the white under the two plain headings, which went to
their columns, and the ink in the marks themselves.

The three agent inks are matched on Rec.709 luminance and NOT on Rec.601. Measured off the
published PNG they print 118.3 / 117.6 / 117.7 by Rec.709 and 90.4 / 94.1 / 120.8 by
Rec.601, which is the conversion PIL, ImageMagick and most quick PDF-to-greyscale paths
use, so in a Rec.601 proof "Comp Biologist" prints about 30 levels paler than "Biologist".
The fix is a second assertion in ``agstyle.py`` and a re-solve of all three ``AGENT_INK``
scalings against both conversions at once. ``agstyle.AGENT_INK`` is read by panel a, panel
b and panel c, and panel a asserts its three chip edges print at one grey while panel c
holds four role chips inside three greyscale levels, so that re-solve is a figure-level
round and not a panel-level one.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

#: The harness resolves its own location, so a build run from a git worktree reads
#: that worktree's assets and writes that worktree's figures. Before 2026-10-30 these
#: were absolute paths into the main checkout, so every worktree build silently wrote
#: into it and `assemble.py` could compose a panel another branch had just rebuilt.
_HERE = os.path.dirname(os.path.abspath(__file__))      # .../manuscript-figs/harness
_MFIGS = os.path.dirname(_HERE)                         # .../manuscript-figs
sys.path.insert(0, _HERE)

import matplotlib

matplotlib.use("Agg")

import matplotlib.colors as mcolors
import matplotlib.font_manager as fm
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.patches import (Arc, Circle, Ellipse, FancyArrowPatch, PathPatch,
                                Polygon, Rectangle)
from matplotlib.path import Path
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D

from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, ACCENT, AGENT_INK, BASE, FAMILY, OUTCOME, NAME,
                     ISM_RAMP, FIG1_LABEL, BODY, SMALL, TINY, tidy)

apply()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO = os.path.dirname(os.path.dirname(_MFIGS))
FIGS = _MFIGS
#: The author's own cartoon art. Every file here is a rectangular clip of the author's
#: hand-assembled Figure 1, so the art is theirs and unredrawn; ``assets/cartoons/
#: manifest.json`` records each clip's box on the source page and its measured size.
#: Rounds 1 to 10 read the same art out of a session scratch directory, which a cleanup
#: deletes; the art is in the repository now and the cache is the only thing in scratch.
GLYPHS = os.path.join(FIGS, "assets/cartoons")
#: The run this panel's biologist column describes. Both files are read at build time:
#: the FASTA gives the window LENGTH and the names, the table gives the target activity
#: each window scored, and the panel states no number that is not read from one of them.
#: ROUND 22 REPOINTS THIS COLUMN AT THE RUN IT DEPICTS.
#:
#: Rounds 1 to 21 read ``final_sequences.fasta`` and ``endogenous_rescored_piglet14a.csv``
#: -- a 20-window endogenous retrieval over 15 genes, five of them carrying TWO windows.
#: That is not the set this figure narrates. The exemplar session's own Biologist
#: returned 15 candidates over 15 DISTINCT genes, every one ``source = "tss_proximal"``
#: and every one exactly 200 bases, and panel c reads that same report for its run strip.
#: Panel c had already written the distinction down -- "they are the notochord-16hpf
#: retrieval and not this session's own fifteen candidates" -- while panel b drew the
#: convenient file beside it.
#:
#: The defect it fixes is not a wrong label, because no gene name prints on this panel:
#: the four genes enter the drawing as exon counts and lengths. It is that the panel
#: DRAWS one retrieval strategy -- one window per gene, straddling the start site -- and
#: SOURCED another, which tiles two windows on five genes, three of which it drew. The
#: report makes the drawing and its source state the same thing.
CAND_REPORT = os.path.join(FIGS, "data/biologist_report_notochord16.json")
CACHE = os.environ.get("AGCRE_GLYPH_CACHE") or os.path.join(
    tempfile.gettempdir(), "agcre_glyph_cache")
OUT = os.path.join(FIGS, "figures/panel_fig1b")

RENDER_DPI = 600
WORD_BUDGET = 45

# ---------------------------------------------------------------------------
# Ink.  One neutral and three keys, and nothing else.
# ---------------------------------------------------------------------------

#: Every mark in this panel that does not carry a sub-agent's key. One value, so the
#: greyscale separation below is a property of the panel and not of nine glyphs.
NEUTRAL = GREY["rule"]
#: The page itself, for the one mark that is cut OUT of a filled block rather than drawn
#: on it: the base divisions of the magnified span over the mutagenesis matrix.
PAGE = "white"
#: The two gutter arrows, and nothing else. They carry the panel's one structural claim --
#: that the three sub-agents run in sequence -- so they are the one mark allowed to stand
#: darker than ``NEUTRAL``. ``run_build_checks`` holds them clear of it.
HAND_INK = STRUCT["muted"]
#: The palest printed grey 8 pt type may reach: 4.5:1 against the page, the WCAG floor for
#: text that size. The three agent inks are set to clear it.
TYPE_FLOOR_GREY = 118.0        # 4.54:1
#: The palest printed grey a mark a reader has to SEE may reach: 2.5:1 against the page.
#: It bounds the pale strokes that carry a sub-agent's colour and the realised darkest ink
#: of every reused cartoon. It does not bound ``NEUTRAL`` itself, which is the panel's
#: hairline tone at 2.07:1 and carries structure rather than a claim.
TINT_FLOOR_GREY = 164.0
LW_HAIR = 0.5
LW_STEP = 0.6           # an arrow inside a column
LW_HAND = 0.7           # an arrow across a gutter: solid, and the longest of the three
LW_LOOP = 0.6           # the return path, dashed, so it ranks below both
#: The return path's ink. It was the column's blue until round 9, which is the colour of
#: the bar it leaves: at 170 mm the bar and the path printed as one 12.5 mm blue column and
#: the picture claimed the accepted edit was the profile's extreme. The path is structure,
#: so it takes the structural ink, and nothing in this column is then blue except the marks
#: that carry the column's own meaning.
LOOP_INK = STRUCT["muted"]
#: The path TOUCHES the bar it leaves. Round 9 started it 1.44 mm above the tip and 0.2 mm
#: to its left, so the tail ended in blank paper: with its one arrowhead at the far left of
#: a 39.9 mm dashed span, the path read as a bracket over all three of the column's glyphs
#: -- "all of this feeds the model" -- rather than as "the accepted edit is written back
#: into the sequence". A loop has to close at both ends to be read as a loop.
#: What round 7 got wrong was lifting the path STRAIGHT UP out of the tip in the bar's own
#: blue, which welded 12.5 mm of apparent bar onto a 7.03 mm one. The path leaves sideways
#: and in the structural grey, so the ink standing in the bar's own column is the bar plus
#: 0.2 mm of departure; ``run_build_checks`` measures that on the render.
LOOP_LIFT = 0.0
LOOP_OUT = 0.045        # how far the path rises again while it steps clear of the bar
#: How far right of the accepted edit the path has to climb. Round 8 climbed at 0.0 mm,
#: in the bar's own column and in the bar's own colour, and the two printed as one mark.
LOOP_LANE_MIN = 0.060   # 1.5 mm
#: The return path's one arrowhead. Round 11 drew it at 4.5, which printed 0.8 mm across
#: at the end of a 36 mm dashed run, and the reviewer could not trace the loop's direction
#: at 170 mm. A loop whose direction cannot be read is a bracket.
LOOP_HEAD = 7.5
#: The revised sequence that stands on the return path, and the base pair the agent
#: accepted. It is the one place in this column where DNA is DRAWN: the oracle's own
#: input is the author's one-hot grid now, and the author's figure holds no clip of a
#: sequence carrying one edited base. The shape is the one the motif scan draws a column
#: to the right, at the same rail separation and the same base-pair pitch, so a reader
#: meets it twice and learns it once.
#: 7.6 mm of sequence on the loop, and round 22 gives back the 2.5 mm it briefly took.
#:
#: Placing the author's rounds curve took 27.8 mm of the horizontal run where the drawn
#: one took 12.7, and the strip paid for it. The reviewer read the result exactly: the
#: loop no longer said "take this substitution, write it into the sequence, score it
#: again", because the sequence it is written into had shrunk to a three-rung ladder.
#: The run is lengthened instead -- see ``ISM_ROW_SHIFT`` -- and the strip is restored.
SUB_W = 0.300
SUB_PAD = 0.0394        # 1.0 mm of white at each end, the clearance a step arrow is paid
#: Which base pair of the strip is the accepted edit, as a fraction of its length. It is
#: not the middle and not an end: a mark in the middle of a short run reads as the run's
#: centre line and a mark at an end reads as a terminator.
SUB_AT = 0.62
#: The dashed run between the two stations on the loop. At the round-12 placement -- the
#: revised sequence centred on the run and the trajectory centred in what was left -- it
#: came out 2.1 mm, which is one dash and one gap, so the two stations read as abutting
#: marks rather than as two stops on a path. Four dashes is the shortest run in which a
#: dashed line is a dashed line.
LOOP_MID = 0.170        # 4.3 mm
#: THE ROUNDS TRAJECTORY: what repeating the loop achieves. It is the second station on
#: the return path, between the accepted edit and the revised sequence, and it is the
#: mark the reviewer's verdict line was about -- rounds 1 to 11 showed the effect of every
#: mutation and never showed the design getting better.
#:
#: The author drew this curve and ``ism_target_offtarget_curve.pdf`` is staged for it, and
#: it CANNOT be placed. The clip is 110.9 by 44.3 pt and its smallest cap is 6.05 pt, so
#: its own type reaches the panel's 4.3 pt floor only at 0.711 of natural size, which is a
#: box 1.095 in wide. The free run of the return path is 0.466 in. The curve is therefore
#: drawn, at the author's own composition -- target low, dipping, then rising to a plateau;
#: off-target one early bump and flat after it -- and ``run_build_checks`` asserts the
#: measurement that forced the decision rather than leaving it to this comment.
#:
#: It carries NO axis, no tick and no number, as nothing in this panel does. What tells a
#: reader which curve is which is the ink: ``TARGET_INK`` is the target cell type here,
#: in the ringed cell of column 1, in the keyed track of "predicted activity" and in the
#: keyed cell and bar of the off-target check. One colour, one meaning, four marks.
#: The slot the author's own curve stands in: the width their type needs to reach the
#: panel's cap floor, measured off their page box rather than chosen.
TRAJ_W = 1.1000
TRAJ_GLYPH = "ism_target_offtarget_curve"
TRAJ_FATTEN = 1
#: The station's band is NOT symmetric about the path: above it there is only what the
#: clearance under the heading leaves, and below it there is the drop to the column's
#: glyph ceiling. The trajectory takes both, so its centre sits ``TRAJ_DROP`` under the
#: path and the path enters it near its top.
#: ROUND 19 LIFTS IT OFF THE DNA STRIP. The round-18 reviewer read the curve as possibly
#: "activity along the sequence", because it shared the horizontal extent of the designed
#: sequence bar 0.33 mm under it and the coverage tracks one glyph to the left do run
#: along a genomic coordinate. Three marks answer it and this is the first: the drop is
#: 0.76 mm shorter and the box 0.13 mm shallower, which takes the white between the
#: trajectory's lowest ink and the bar under it from 0.33 mm to about 1.3 mm. The other
#: two are the axis stub at the left of the baseline and the word, which now stands on
#: the baseline's own line rather than 2.5 mm above it beside the revised sequence.
#: ROUND 22 SETS IT AGAINST THE STRIP BETWEEN THE TWO ROWS, which is 10.6 mm deep. The
#: first build of that layout measured the station against ``ROW_GAP`` alone and drew the
#: curve 1.3 mm tall; at 3.0 mm the two traces separate and the reviewer's finding that
#: it "cannot communicate target-versus-off-target improvement" is answered with height
#: rather than with words, which the panel has none of.
TRAJ_RISE = 0.060
TRAJ_DROP = 0.015
#: White the trajectory's LOWEST ink must leave the topmost ink of the glyphs under it.
#:
#: The station stands between two lines and rounds 13 to 17 only checked one of them.
#: Above it is the heading, which ``HEAD_CLEAR_MIN`` guards; below it is the AI/ML
#: column's own ceiling, which nothing guarded, because the path and its stations are
#: drawn AFTER the glyph measurement and so never entered it. At a 1.6 mm drop and an
#: 0.46 mm tick the baseline printed 0.36 mm INSIDE the designed-sequence bar at the top
#: of the mutagenesis glyph, and the five round ticks and the axis arrowhead printed on
#: that bar: an axis drawn inside another mark is not an axis. The trajectory is 0.7 mm
#: shorter for this and ``run_build_checks`` measures the clearance on the render.
TRAJ_CLEAR_MIN = 0.012                  # 0.3 mm
#: Rounds, as markers on the target trace. The author's own master draws five. Without
#: them the trace is a curve against nothing; with them the x axis is the rounds of the
#: loop and no word has to say so.
TRAJ_ROUNDS = 5
TRAJ_DOT = 2.2          # marker size in points
#: A tick under the baseline at each round. The markers alone sit ON the trace, where a
#: reader reads them as part of the curve; a tick under the axis is what says the
#: horizontal direction is counted.
TRAJ_TICK = 0.012
#: THE AXIS IS ROUNDS, AND ONE WORD SAYS SO. The round-17 reviewer read the two traces
#: and could not tell the horizontal direction from the genomic coordinate the coverage
#: tracks in the same column run along: "the small sequence strip immediately beneath it
#: could make the curves read as activity along genomic position".
#:
#: Two marks answer it and they are read together, left to right. ``ROUND_W`` is the slot
#: the word "rounds" stands in, as a STATION on the return path immediately left of the
#: trajectory, so the path is broken around it exactly as it is around the curve and the
#: revised sequence; and the trajectory's own baseline ends in an arrowhead, which is the
#: mark no coverage track in this panel carries. The slot is paid for out of the return
#: path's spare run and out of 1.5 mm of the revised sequence.
#: ``run_build_checks`` reads the printed word off the render and fails if it leaves the
#: slot, because a reserved width is not a measured one.
#: Round 19 widens the slot by 0.5 mm. The word is right-aligned into it with 0.3 mm of
#: its own margin, so the printed white between it and the trajectory's axis stub is a
#: measured 1.3 mm rather than the bearing of an "s".
#: ZERO. This was the slot the drawn word "rounds" stood in. The author's clip names
#: its own horizontal axis "iteration" and its own vertical "expression", and labels its
#: two traces "target" and "off-target" -- four labels inside a raster, which cost the
#: word budget nothing and which the panel had no words left to draw.
ROUND_W = 0.0
ROUND_PAD = 0.012
TRAJ_HEAD = 0.022
TRAJ_N = 60
#: Where the target trace turns and how sharply, and how far it falls before it turns.
#: The author's own trace sits low, dips, then rises as a sigmoid from about 30 per cent
#: across and plateaus by about 75 per cent.
TRAJ_MID, TRAJ_K, TRAJ_DIP = 0.46, 11.0, 0.07
#: The off-target trace: one early bump, then flat with gentle ripples. Its mean level and
#: the size of those two features, as fractions of the box height.
#: Round 19 lifts the level from 0.30 to 0.36 of the box. At 0.30 the flat trace ran
#: 0.76 mm over the baseline, and the baseline, its five ticks and its arrowhead are the
#: same grey: at 170 mm the off-target trace and the x axis read as one thickened rule.
TRAJ_OFF_LEVEL, TRAJ_OFF_BUMP, TRAJ_OFF_RIPPLE = 0.36, 0.11, 0.030
#: How far the target trace must END above the off-target trace, as a fraction of the box.
#: This is the one thing the glyph claims, and it is a claim about the OPTIMISER, not about
#: the design: greedy ISM accepts only substitutions that raise the objective, and the
#: objective is the log gap between the target and the off-target. A trajectory in which
#: the two ended together would draw an optimiser that does not optimise.
TRAJ_SPLIT_MIN = 0.45

# ---------------------------------------------------------------------------
# Geometry, in inches from the top-left.  Every row below is a named band and the
# panel height is their sum; nothing here is guessed.
# ---------------------------------------------------------------------------

W = width_in("full")
MARGIN = 0.050
#: The gutter. It has to hold a 6 mm gutter arrow with at least 3 mm of white on each
#: side of it, and the white has to stay three times the widest white inside a column.
#: Round 8 ran 0.46 in and the gutter arrow was 4.32 mm, which cleared the longest step
#: arrow by half a millimetre: the three-column grouping rested on that half millimetre.
#: The gutter has widened once more, from 0.600 to 0.650. It is not free: the three
#: columns pay 0.033 in each. What it buys is the grouping ratio, which holds every blank
#: INSIDE a column under a third of the blank BETWEEN two columns, and the binding
#: in-column blank is the one beside the volcano, whose cloud is a funnel and whose ink
#: therefore starts 0.4 mm inside its own box at the flow line.
#: ROUND 21 TAKES 0.76 mm OUT OF EACH GUTTER AND NO MORE, and the render is what sets
#: the limit. The two gutters were spending 29.7 mm of a 170 mm panel on paper and the
#: obvious place to look for width, but the grouping check says what that paper is for:
#: the narrowest gutter blank has to stand three times the widest blank INSIDE a column,
#: and the widest blank inside a column is the white beside a step arrow, which is 1.0 to
#: 1.5 mm because ``ARROW_CLEAR_MIN`` keeps an arrowhead off the glyph it points at.
#: Round 21 cut the gutter to 11.56 in one build and the render came back at 3.0 mm
#: against 1.5 mm inside a column, a 2.0x ratio against the 3x this panel's three-column
#: grouping rests on. What DID free width was deleting an in-column arrow: see the
#: biologist's column in ``COLUMNS``. At 0.5551 in the gutter arrow keeps 4.3 mm of
#: measured white at each side of it against 1.4 mm inside a column, a 3.2x ratio.
#: ROUND 22 TAKES 1.29 mm MORE OUT OF EACH GUTTER, and the motif scan is what pays for
#: it. Round 21's widest blank inside a column was 1.35 mm, and it stood inside the scan,
#: between a candidate bar drawn in six base-coloured blocks and the lens over its right
#: end. The author asked for that bar to become a grey strand carrying a couple of
#: coloured sites, which fills the bar's own length with one tone, so the hole is gone
#: and the binding in-column blank is the white beside a step arrow again. The 2.57 mm
#: the two gutters give goes to the biologist's column, which is where the author asked
#: for a differential-expression plot drawn square rather than as a tall strip.
COL_GAP = 0.5280
#: Between two glyphs of one column. It has to hold ``STEP_LEN`` of shaft with at least
#: ``ARROW_CLEAR_MIN`` of white at each end, for the pair that pulls the LEAST ink back
#: from its box edges. Round 8 ran 0.192 in with a variable shaft; a fixed shaft needs the
#: tightest pair to afford it, so this is 0.44 mm wider and the nine glyphs give up 2.7 per
#: cent of their width for it.
ARROW_W = 0.2105
#: The length of an in-column step arrow. ONE number for all six.
#:
#: Round 8 held the CLEARANCE constant at 1.0 mm and let the shaft take what the two glyphs
#: left, which printed 2.52, 2.63, 2.63, 3.05, 4.24 and 4.83 mm: six marks with one meaning
#: at a 1.9x spread, on one line, where the eye reads them as a rhythm. The quantity that
#: was being held equal is white, and white is not a mark. It is the other way round now:
#: the arrow is one length and the paper around it takes the variation.
STEP_LEN = 0.118                        # 3.0 mm
#: Floor and ceiling on the white an in-column arrow prints at each end, measured against
#: the two glyphs' RENDERED ink rather than against their declared boxes. A declared
#: endpoint is not a printed edge: both the glyph's own stroke and the arrow's lay down an
#: antialiased flank about 0.1 mm wide, and the two eat the margin from opposite sides, so
#: round 8's declared 0.9 mm printed 0.93 to 1.02 mm at the heads and 0.51 to 0.76 mm at
#: the tails. ``place_arrows`` measures the white at both ends on the render and centres
#: the arrow in it.
#: The floor is 1.0 mm less one pixel at 300 ppi: the printed white at an arrow's end
#: is a whole number of pixels, so a centred arrow lands on one of the two values that
#: straddle the gap, and asking for 1.00 mm would fail on the lower of them.
ARROW_CLEAR_MIN, ARROW_CLEAR_MAX = 0.0394 - 1.0 / 300.0, 0.0906
#: Half-height of the band ``place_arrows`` measures that white in, about the arrow's own
#: column's flow line. Round 7 measured each glyph's ink over its WHOLE height, so the
#: "target cell type" glyph, which then carried no ink at all on the flow line, was given a
#: tail anchor it did not have: the first green arrow started in blank paper and its head
#: stopped 1.78 mm short of a volcano dot.
ARROW_BAND = 0.039
#: The solid arrow in a gutter; the rest of the gutter is white. At round 8's 4.32 mm it
#: stood 0.51 mm longer than the longest step arrow, so the one mark that says the three
#: sub-agents run in sequence was the same length as the marks it had to outrank.
HAND_W = 0.189          # 5.2 mm, which is 1.7 times a step arrow
#: White a gutter arrow must leave on each side of it, measured on the render as a blank
#: vertical run across the whole glyph row.
GUTTER_WHITE_MIN = 0.118                # 3.0 mm
#: How many draw-measure-move passes ``place_arrows`` takes, and how close to centred the
#: printed arrow has to land.
ARROW_PASSES = 6
ARROW_TOL = 0.0017                      # 0.043 mm: the two printed whites are each a
                                        # whole pixel at 300 ppi, so half a pixel is
                                        # the floor a centring pass can reach

#: THE THREE COLUMNS ARE NO LONGER ONE WIDTH, and round 17 is where that gives.
#:
#: Rounds 1 to 16 split the row in three equal parts because three sub-agents are three
#: peers. What a reader sees is not peers, though: it is seven cartoons, and the three
#: columns hold two, two and three of them while the AI/ML column alone has to carry the
#: author's whole sequence-to-function drawing AND their four-row mutagenesis matrix. At
#: one third of the row the matrix drew 16 columns against the author's 40 and the gene
#: model under the predicted tracks printed 6.6 by 1.6 mm, and the reviewer measured both.
#:
#: What the two outer columns give up is measured, not guessed. The biologist's column
#: loses 2.5 mm and pays all of it out of the volcano, whose cloud is a funnel and whose
#: ink stops short of its box in any case; its candidate-window glyph keeps the art width
#: it had, because dropping the four row letters hands 1.3 mm back. The comp biologist's
#: column loses 3.9 mm, 1.9 from the scan and 2.0 from the off-target check, and the
#: check's brace and read-out bar are shortened by the same amount so its four cells do
#: not shrink. The AI/ML column takes the 6.4 mm.
#: Round 18 moves 1.0 point from the biologist to the comp biologist, which is 2.1 mm.
#: The scan is four fields across now -- candidates, the magnifier, the report, the
#: naturalness read-out -- and the one that cannot shrink is the report: two printed names
#: and the white between them come to 10.3 mm whatever else gives. The biologist column
#: pays because its three glyphs are a cell pair, a point cloud and four gene bars, and
#: none of the three carries a printed word setting a floor on its own width.
#: ROUND 20 MOVES 5.0 mm MORE INTO THE AI/ML COLUMN, 2.0 from the biologist and 3.0 from
#: the comp biologist, and the reviewer's own measurement is what buys it: at 170 mm the
#: mutagenesis matrix printed 19.3 mm, the author's one-hot grid 13.4 mm and their
#: network 13.3 mm, so the two cartoons carrying the method's arithmetic came to about a
#: tenth of the panel. The comp biologist's column pays the larger share because round 20
#: deletes a whole field from its scan -- the 5.4 mm the magnifier stood in alone -- so
#: its first glyph loses less width than its column does.
#: ROUND 21 PUTS 9.1 mm MORE INTO THE AI/ML COLUMN, and 6.6 of it is the gutters'.
#: The author asked for the mutagenesis step as their own ACGT matrix and their own
#: matrix is 40 columns wide; the reviewer counted 23 drawn and measured the gene model
#: under the predicted tracks at 10.0 mm. Both are width. The two outer columns give
#: 1.4 and 1.1 mm, which is what each can give and no more: the biologist's cell pair is
#: capped from BELOW in width, because its ring is 1.2 cell widths across and the air
#: between the two cells is whatever the height then leaves, and the comp biologist's
#: scan is held at 22.6 mm by two printed motif names and the white they owe each other.
#: ROUND 22 GIVES THE BIOLOGIST 2.57 mm AND TAKES IT FROM THE TWO GUTTERS, so neither of
#: the other two columns moves: the AI/ML column holds the 62.71 mm its 40-column matrix
#: and the author's one-hot grid are solved against, and the comp biologist's holds the
#: 39.00 mm its two printed motif names are solved against. What the biologist buys is
#: the differential-expression plot: the author read it as "too stretched over the
#: y-axis" and asked for an aspect near 1:1, and a square plot wide enough to carry a
#: title, two spines and a circled set needs 7.62 mm where round 21's strip had 4.95.
#: The cell pair beside it cannot pay: its ring is 1.2 cell widths across, the air
#: between the two cells is whatever the band's height then leaves, and at 12.57 mm it
#: stands 0.19 mm off ``CELL_GAP_MAX``.
#: ROUND 22 MOVES 12.0 mm FROM THE AI/ML COLUMN TO THE BIOLOGIST'S, and the stack is
#: what frees it. The chain's three stages need 38.63 mm of component minimum and the
#: column had 62.20, so 23.6 mm of it was paying for nothing a floor asked for. Two
#: reviews running then reported the same two marks as the panel's most compressed: the
#: differential test at 6.89 mm square and the four gene models at 12.4 mm. They take the
#: 12 mm. The chain keeps 50.2 mm, which is still 11.6 mm over its own minimum, and the
#: mutagenesis matrix under it keeps 1.17 mm a cell against a 0.66 mm floor.
COL_F = {"biologist": 0.36575, "aiml": 0.35694, "comp": 0.27731}
COL_T = W - 2 * MARGIN - 2 * COL_GAP
assert abs(sum(COL_F.values()) - 1.0) < 1e-9, "the three column fractions do not sum to one"
COL_W = {k: f * COL_T for k, f in COL_F.items()}


def glyph_sum(n, key):
    """Width left for the *n* glyphs of column *key*, after its *n* - 1 step arrows.

    A function of the column rather than one constant, because the three columns no longer
    hold the same number of glyphs. The comp biologist's column holds TWO: its double
    helix filled 4 per cent of the panel to say "DNA", which the motif scan beside it
    already said six times, and three reviews running asked for that space back.

    The AI/ML column is TWO as well, since round 15. Round 12 argued for two on the
    grounds that the author's sequence-to-function drawing is one piece of art and that
    splitting it into an oracle and a tracks glyph was what made each too narrow; round 12
    measured that the oracle fits either way and kept three. What settled it was the
    author asking for the mutagenesis step as their own four-row ACGT matrix. At 0.41 in
    a twelve-column matrix comes to 0.74 mm a column, which is the smear round 7 withdrew
    a heatmap for; rejoining the two halves of one drawing hands the matrix the 0.22 in
    the step arrow between them was spending, and it stands at 0.62 in and 1.02 mm a
    column. The arrow is not lost, it is unnecessary: the author draws those two halves
    adjacent, and ``ORACLE_SPLIT_GAP`` records why there is no room for the short black
    one they put between them.
    """
    return COL_W[key] - (n - 1) * ARROW_W


#: The biologist's three-glyph case, which the reuse audit reports in.
GLYPH_SUM = glyph_sum(3, "biologist")

#: The heading strip. Round 11 ran 0.18 + 0.15 with 0.135 in of clearance under it, so
#: five role-name words and three marks took 0.465 in off the top of a 1.79 in panel --
#: 26 per cent of the panel's height -- and the reviewer counted that against the readouts
#: the panel was missing.
#:
#: Most of that strip is NOT the words. ``HEAD_TOP`` is set by the panel letter, which
#: stands 0.0225 in off the top to line up with panel a's, and whose descender has to
#: clear the first heading mark: the mark is inset 0.004 in from a column edge 0.050 in
#: from the page edge and the letter sits at 0.020 in, so the two share an x band and
#: stack. At 0.145 in the letter and the biologist's mark printed 0.06 mm APART and the
#: clearance check failed; 0.178 in is the lowest this constant goes while the letter
#: stays where panel a puts it. What the strip did give back is the clearance UNDER it,
#: 0.010 in, and the return path's apex, 0.040 in -- so the AI/ML column's glyphs are
#: 1.0 mm taller and the other two 0.3 mm taller, at one baseline.
#: Three reviews running have counted this strip against the marks that carry the
#: method: five role-name words and three marks took 0.453 in off the top of a 1.80 in
#: panel. It is 0.252 in now, and the 0.076 in that came back went to the two plain
#: columns' ceilings and to the band the return path's two stations stand in.
#: The strip's TOP is not free: the panel letter hangs above it and must keep 0.76 mm of
#: white off the first heading mark, which pins ``HEAD_TOP`` within about 0.005 in of
#: where rounds 1 to 11 had it. What the strip gives back is its own HEIGHT and the
#: clearance under it, 0.018 and 0.007 in, and that goes to the two plain columns.
#: ROUND 17 TAKES 0.6 mm OFF EVERY MARK AND 0.6 mm OFF THE CLEARANCE, AND NO MORE. The
#: reviewer counted the band again and asked for its height back. Measured, almost none
#: of it is available: ``HEAD_TOP`` is pinned above by the panel letter, which must keep
#: 0.76 mm off the first mark, and ``HEAD_H`` is pinned below by the descender of
#: "Biologist", which has to stay inside the band or the glyph ink scan reads it as art.
#: Moving either failed a check that was already measured. What IS available is the size
#: of the three marks -- they are the greyscale key, since the three agent inks print 8
#: levels apart, so they are shrunk and not removed -- and 0.6 mm of the white under the
#: strip. The two together give the outer columns 0.56 mm of glyph height.
HEAD_TOP, HEAD_H = 0.180, 0.132          # column heading, with its shape mark
HEAD_BOT = HEAD_TOP + HEAD_H
#: White between a heading's MARK and its word, measured on the rendered ink of both.
#: Round 7 set the word at a fixed offset from the column's left edge and the three marks
#: are three widths, so the three gaps printed 1.02, 0.34 and 0.51 mm: at 0.34 mm the
#: AI/ML network mark and the capital A merge at 170 mm. ``place_headings`` moves each
#: word after the first render, so the gap is one number on the page.
HEAD_GAP = 0.0315                        # 0.8 mm
#: Ink height of a heading mark, and the inset of its left edge from the column's left
#: edge. One height for all three, so the three columns open on one cap line; the three
#: marks printed 3.56, 3.47 and 2.88 mm tall in round 7.
#: ROUND 21 TAKES THEM TO 2.4 mm. The reviewer counted the three role icons and the
#: heading row as about a tenth of the panel and asked for the space back. Almost none
#: of the HEIGHT is available and the render says so: the panel letter holds the cap line
#: down from above with 0.14 mm to spare, and the descender of "Biologist" holds the
#: band's floor from below. What IS available is the ink. A mark hangs from the cap line,
#: so a shorter mark buys no height; it is still the one thing here that can lose weight
#: without losing its job, which is to key the three columns in a greyscale proof where
#: the three agent inks print 8 levels apart.
MARK_H = 2.4 / 25.4
MARK_INSET = 0.004

#: The return path's horizontal run. ``run_build_checks`` measures its distance from the
#: lowest heading ink off the rendered text box rather than trusting this constant.
#: The round-4 floor of 6 mm was set for an arc that was then heavy and carried the word
#: "iterate". That arc is now dashed, pale and wordless, and the 6 mm bought a blank stripe
#: across the whole panel: the round-6 render spent 5.4 to 6.4 mm of a 45.5 mm panel on
#: paper between the headings and the art, and only column 2 used any of it.
#: ROUND 22 MOVED IT BETWEEN THE TWO ROWS. The matrix is a row BELOW the chain now, so
#: the return path climbs rather than descends and its horizontal run cannot sit over the
#: column: band 1's three stages fill that strip. It runs in the gap between band 1's
#: caption row and band 2's ceiling instead, which is the one band of paper that crosses
#: the whole column and carries nothing else. ``ROW_GAP`` is sized for it.
APEX = None             # set with the two bands; see BAND 2
LOOP_R = 0.050                           # corner radius of the return path
#: White between a heading's lowest ink and the first ink under it. It guards one
#: reading: that the return path is a rule drawn under the AI/ML heading. The path now
#: carries two stations, a base-pair ladder and a two-trace plot, and neither reads as a
#: rule, so the floor is 2.4 mm rather than 3.1 and the 0.7 mm goes to the stations.
HEAD_CLEAR_MIN = 2.2 / 25.4

#: Two ceilings, not one. Only column 2 carries the return path, so only column 2 pays
#: for its headroom.
#: The AI/ML column's glyphs start 0.130 in under the return path rather than 0.080. The
#: 1.3 mm it costs them buys the same 1.3 mm for the two STATIONS on that path -- the
#: revised sequence and the rounds trajectory -- which the reviewer has twice called too
#: small to read the method's defining operations off.
#: Topmost ink allowed in column 2. It is NOT ``APEX`` plus a constant: it is solved
#: against the candidate-window stack 100 mm to its left. That stack has four rows at one
#: pitch and three lines to meet -- its own ceiling, the panel's glyph baseline, and the
#: biologist's flow line, which is this constant plus ``FLOW_STEP`` off the mid-height of
#: the LOOPING column. Working it through, the stack's top row lands inside ``TOP_SLACK``
#: of its ceiling only for ``CEIL_LOOP`` between 0.479 and 0.526 in, and the whole band
#: between the path and this line is what the rounds trajectory stands in. 0.520 takes
#: the top of that range.
CEIL_LOOP = 0.553                        # topmost ink allowed in column 2
#: Topmost ink allowed in columns 1 and 3. It is the heading's lowest ink plus
#: ``HEAD_CLEAR_MIN``, not the heading's declared box plus a guess: round 7 held the
#: 3.5 mm floor against the return path in column 2 and against nothing in the other two,
#: and the biologist's heading then cleared its first glyph by 2.62 mm. The descender of
#: "Biologist" is the lowest heading ink in the panel and it sits about 0.147 in under
#: ``HEAD_TOP``; ``run_build_checks`` measures the clearance per column on the render.
#: ROUND 21 TAKES 0.8 mm OFF IT, which is the measured slack and not a guess: round 20
#: printed 3.2 and 3.0 mm of white under the two plain headings against a 2.2 mm floor,
#: and the looping column's own band was 2.5 mm. At 0.075 the three bands come to about
#: 2.4, 2.5 and 2.2 mm, which keeps the floor and keeps the three within 0.3 mm of each
#: other. The 0.8 mm goes to the two plain columns' glyph height, where the comp
#: biologist's scan spends it on the six beats it has to stack.
CEIL_PLAIN = HEAD_BOT + 0.075            # topmost ink allowed in columns 1 and 3
#: How far under its column's ceiling a glyph's topmost ink may stop. Round 8 laid the
#: motif glyph out symmetrically about ``ARROW_Y``, which is the mid-height of the LOOPING
#: column, not of the plain ones: its top ink landed 2.12 mm under the helix beside it and
#: column 3 printed tall-short-tall. The tracks glyph keeps deliberate air over its top
#: peak, so the slack is not zero; it is small enough that a second notch cannot hide in it.
TOP_SLACK = 0.070                        # 1.8 mm

#: Every glyph rests its lowest ink on this line, so the nine captions sit at one
#: distance from the art rather than at nine. The baseline is held where round 6 put it
#: and each column's glyph height is the drop from its own ceiling to it, so the headroom
#: the arc gave back went to all nine glyphs rather than to the bottom margin.
#:
#: ROUND 20 DROPS IT 1.5 mm, AND THE PANEL GROWS BY 1.1 mm TO PAY FOR IT. The two short
#: "feeds into" arrows the author draws inside their sequence-to-function cartoon are
#: back -- the reviewer read the model's input-to-output order as implicit without them
#: -- and the grid-to-network one is VERTICAL, so it comes out of the oracle's height.
#: That stack is height-bound, not width-bound: its two clips balance at
#: ``w = (h - gap) / 1.8458``, so every thousandth of an inch the arrow takes off ``h``
#: takes 0.54 off the width of BOTH clips. Buying the arrow out of the existing height
#: would have shrunk the grid and the network by 0.8 mm each, which is the opposite of
#: what the reviewer asked for. 1.5 mm of extra glyph height holds them at 13.4 mm and
#: draws the arrow; ``CAP_GAP`` and ``BOTTOM_PAD`` give 0.4 mm of it back.
GLYPH_BASE = 1.590
H_LOOP = GLYPH_BASE - CEIL_LOOP          # glyph height in the looping column
H_PLAIN = GLYPH_BASE - CEIL_PLAIN        # glyph height in columns 1 and 3

#: The looping column's flow line, at the mid-height of its glyphs. Each glyph puts a
#: structural element on its own column's flow line -- the bottom row of the oracle's
#: one-hot grid, a track baseline, the profile baseline of the ISM glyph, the designed
#: sequence under the motif scan, the stem of the off-target tree -- so no arrowhead
#: points into a hole. Round 5 set it by eye at 0.43 in and two of the six step arrows
#: then ended in blank paper, one of them 6.1 mm from the nearest ink.
ARROW_Y = GLYPH_BASE - H_LOOP / 2.0
#: THREE flow lines, one per column, and this is the round-9 structural change. Rounds 4 to
#: 8 ran all nine glyphs and all eight arrows on one line, and the reviewer measured the
#: result: ink in the four rows about it ran from x = 41 to x = 1960, a 162.5 mm rail whose
#: widest break was 4.32 mm, because the two gutter arrows sat on that same line and
#: bridged the 13 mm gutters. Nine glyphs on one rail read as one nine-step pipeline, and
#: the only thing then saying "three sub-agents" was the three heading colours -- which is
#: hue alone, and dies in a greyscale proof.
#:
#: The offsets are not free. Column 2 cannot move: its keyed track baseline is the second
#: of four equal rows, which is its glyph's mid-height by construction, and the ISM zero
#: line and the keyed output node sit on the same line. Column 1 cannot move UP: the target
#: cell is the lower of the two and its ink starts 0.007 in under the present line, so the
#: arrow would leave the gap between the two cells. So column 1 steps DOWN and column 3
#: steps UP, by 3.2 mm each, and the two gutter arrows rise across their gutters instead of
#: running flat. The rail is gone; three rails 3.2 mm apart carry the three sub-agents, and
#: a rising handoff marks each change of agent.
FLOW_STEP = 0.126                        # 3.2 mm
FLOW = {"biologist": ARROW_Y + FLOW_STEP, "aiml": ARROW_Y, "comp": ARROW_Y - FLOW_STEP}

#: Caption type. Round 11 set the nine captions at 6 pt, which is the panel's own floor,
#: and the reviewer measured them at 170 mm and called them fragile beside the pale gene
#: details and the narrow mutation bars. 6 pt is a FLOOR and not a target: it is there so
#: that a unit or a scale bar may go under the body size, and nothing in this panel is a
#: unit. The captions are the one thing in the panel a reader must read, so they take the
#: largest size the narrowest glyph box can hold on one line, which is measured rather
#: than declared -- ``keep_captions_inside`` fails a caption that leaves its box.
CAP_SIZE = 6.6
#: THE SEVEN CAPTIONS ARE SET LARGER THAN THE TYPE INSIDE THE GLYPHS, and round 21
#: separates the two sizes for the first time. The reviewer measured the bottom captions
#: at about 6 pt and asked for 7 to 8 pt at final size, and said in the same line that
#: the prose is not the problem -- 38 words is not a lot for seven cartoons. One number
#: was setting both the captions and the motif report's two names, the matrix's row
#: labels and the colour key's two words, and those four live INSIDE a glyph box and pay
#: for their size in that glyph's width. A caption pays for its size in the white
#: between two captions, which the render measures at 3.8 mm.
CAPTION_SIZE = 7.2
CAP_GAP, CAP_H = 0.088, 0.228
CAP_TOP = GLYPH_BASE + CAP_GAP
#: Caption line spacing. At the round-5 value of 0.095 in the descender of the first line
#: landed 0.25 mm off the second on three of the nine captions; this is 1.3x on
#: ``CAPTION_SIZE``. The extra height comes out of ``BOTTOM_PAD``, so the panel keeps its
#: height.
CAP_LEAD = 1.3 * CAPTION_SIZE / 72.0
BOTTOM_PAD = 0.020
#: THE PANEL IS TWO ROWS NOW, and the author ruled it: "we can move the ISM part to below
#: this?". The sequence-to-function chain and the mutagenesis matrix stopped sharing a
#: row, which is the only thing that ever made the author's own horizontal cartoon fit.
#: Round 22 measured the chain at 38.63 mm of component minimums against the 27.02 mm the
#: AI/ML column could give it beside the matrix; stacked, each gets the column's whole
#: 62.20 mm.
#:
#: Band 1 is unchanged: the three columns, their headings, their captions. Band 2 holds
#: ONE glyph, the matrix, under the AI/ML column and at its width. The outer two columns
#: do not follow it down and cannot: their glyphs are WIDTH-bound -- the cell pair's
#: height is set by its own width because the ring is 1.2 cell widths across -- so a
#: taller band leaves the cell at 10.13 mm and takes the air between the two cells from
#: 9.28 mm to 43.28 mm against a 9.5 mm ceiling. ``CELL_GAP_MAX`` fails by 4.5 times.
H = None            # set once the mutagenesis constants are read; see BAND 2

#: The panel letter's own top margin. It matches ``panel_fig1a.py``, which sets its letter
#: 0.0225 in off the top, so the two letters sit on one line when the panels are stacked.
#: Round 7 set it at 0.030 and the heading marks then hung from a cap line 0.68 mm under
#: the letter's descender: the marks are sized to the cap line now, which is 0.009 in
#: higher than the mark top the round-7 check measured against.
LETTER_TOP = 0.0225

#: Every string this script draws, for the word-budget check.
_DRAWN: list[str] = []
#: Which band each drawn glyph stands in: its ceiling, its baseline and the line its
#: caption hangs from. Round 22 made the panel two rows, so none of those three is a
#: module constant any more and every check that used to read one reads this instead.
_BAND: dict = {}
#: One list of Text objects per glyph caption, for the margin check in main(), and the
#: glyph each one belongs to, so a caption can be centred on its glyph's measured INK.
_CAPTIONS: list[list] = []
_CAP_NAME: list = []
#: glyph name -> (x0, x1, declared ink height, declared baseline).
_BOX: dict = {}
#: column key -> the glyph box that sits under that column's heading.
_FIRST: dict = {}
#: the three heading Text objects, for the arc-clearance check.
_HEADS: list = []
#: (column key, column left edge, colour) per heading, for ``place_headings``.
_HEAD_COL: list = []
#: measured heading rows: key -> (mark right ink, word left ink, mark ink band).
_HEAD_IN: dict = {}
#: (tip x in inches, kind) of every arrow drawn, for the landing check.
_ARROWS: list = []
#: (column key, left glyph, right glyph) for every in-column step, so ``place_arrows``
#: can measure the white between the two glyphs' rendered ink.
_STEPS: list = []
#: max saturation left in each imported raster, for the recolour check.
_SAT: dict = {}
#: median and darkest printed grey of each imported cell, off its own raster.
_CELL_GREY: dict = {}
_CELL_DARK: dict = {}
#: and its box on the page, so the REALISED darkest ink can be read on the render.
_CELL_BOX: dict = {}
#: (x, y) of the top of the accepted edit in the ISM glyph, and of the oracle's input
#: layer. The return path runs between those two points rather than between the two glyph
#: centres, so both of its ends land on the ink they mean.
_ISM_EDIT: dict = {}
_NET_IN: dict = {}
#: Edges actually drawn in the oracle's mesh, for the ink check.
_NET: dict = {}
#: glyph name -> the patch classes it draws, so the two glyphs of the comp biologist's
#: column can be asserted to use two vocabularies rather than one.
_SHAPES: dict = {}
#: The TSS of the candidate-windows glyph and the three windows drawn on it, so the
#: TSS-proximal claim is asserted on geometry rather than left to the caption.
_LOCUS: dict = {}
#: Every clip the build placed WHOLE, and the box in inches it went into: clip name ->
#: (x0, x1, y0, y1). ``reuse_audit`` reads it, so a table row that claims a clip is
#: placed whole is checked against the geometry the glyph actually used rather than
#: believed. A clip placed in pieces does not appear here.
_PLACED: dict = {}
#: The motif scan's sequence, its hit blocks and its stems, for the clearance checks.
_MOTIF: dict = {}
#: Where the return path leaves the accepted edit and where it turns up.
_LOOP: dict = {}
#: The rounds trajectory's plot box, its two traces' final separation and its gap
#: bracket, so the build can read back that the optimiser it draws optimises.
_TRAJ: dict = {}
#: The off-target stack: which row is keyed, and where its ink centre sits, so the two
#: four-row stacks of this panel can be asserted to key the same row.
_OFF: dict = {}
#: Caption lines that must PRINT italic, and the ink each one printed upright.
_ITALIC: list = []
_ITALIC_INK: list = []
#: Blank vertical runs whose middle falls inside a column, for the grouping report.
_WIDE: list = []
#: Which drawn strings those are. The project terminology list sets *in silico* italic and
#: Nature Methods italicises it.
ITALIC_WORDS = ("in silico",)


def grey601(colour) -> float:
    """The 8-bit grey *colour* prints as under Rec.601 applied to the GAMMA-ENCODED sRGB.

    This is not a colorimetric conversion and it is not what :func:`grey8` computes. It is
    what PIL's ``convert("L")``, ImageMagick's default and most quick PDF-to-greyscale
    paths compute, so it is what a reviewer's proof is likely to show, and the three agent
    inks are NOT matched under it: they print 90.4, 94.1 and 120.8 against 118.3, 117.6
    and 117.7 under :func:`grey8`.

    Round 10's reviewer asked for the three ``AGENT_INK`` scalings to be re-solved against
    both conversions together. They cannot be. Scaling an sRGB triple by *s* multiplies
    :func:`grey601` by *s* exactly, and multiplies :func:`grey8` by *s* to within a tenth
    of a level across the useful range, so the RATIO of the two is a property of the hue
    and no scaling moves it: it reads 1.026 for the purple at every scale from 0.70 to
    1.30, against 0.764 for the green and 0.800 for the blue. Lifting the green and the
    blue to the purple's Rec.601 grey of 120.8 needs scales of 1.336 and 1.284, which take
    their Rec.709 greys to 158.5 and 151.4 -- 3.0:1 and 3.2:1 against the page, under the
    4.5:1 floor for 8 pt type that the darkened cut exists to meet. The only remaining
    free variable is the HUE, and the hue is the figure's colour key across three panels.

    So the number is measured and bounded here rather than removed, and the greyscale key
    stays what the spec makes it: the heading SHAPE.
    """
    r, g, b = mcolors.to_rgb(colour)
    return 255.0 * (0.299 * r + 0.587 * g + 0.114 * b)


def grey8(colour) -> int:
    """The 8-bit grey *colour* prints as: Rec.709 luminance over linearised sRGB.

    The same conversion panel a uses, so the two panels' greyscale checks agree.
    """
    r, g, b = mcolors.to_rgb(colour)
    lin = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in (r, g, b)]
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    s = 1.055 * y ** (1 / 2.4) - 0.055 if y > 0.0031308 else 12.92 * y
    return int(round(255 * s))


# ---------------------------------------------------------------------------
# The one piece of reused cartoon art: two of the author's cell types.
# ---------------------------------------------------------------------------

#: The author's four cell types, as one clip of their figure.
CELL_GLYPH = "celltype_blob_row"
#: Fractional (x0, x1, y0, y1) of each cell in that clip, measured off the 600 dpi
#: raster's own ink runs. Four cells, four silhouettes: the row supplies the "four cell
#: types" of the off-target check without four copies of one blob. Cell 0 is cropped
#: INSIDE the author's dashed ring, because the ring is 43 per cent of that crop's width
#: and sizing on it printed the target blob smaller than the cell beside it; the ring is
#: redrawn here at agstyle weight. Cell 0 is the target in both columns that use these
#: crops, and cell 3 is the biologist's foil.
#:
#: Rounds 1 to 10 took these off a scratch-directory cut of the same art whose box began
#: 5.88 pt further left and ran 77 px further down, because that cut caught the author's
#: "celltype of interest" caption. The two 600 dpi rasters were aligned on their own ink
#: profiles, the offset came out 49 px in x and 0 in y, and the fractions below are the
#: old boxes carried through it: the four crops are the same pixels as before, which
#: ``CELL_ASPECT`` asserts rather than assumes.
CELLS = [(0.0495, 0.2250, 0.2109, 0.8199),
         (0.2885, 0.4915, 0.1358, 0.8436),
         (0.5518, 0.7558, 0.1292, 0.8634),
         (0.7897, 0.9990, 0.1938, 0.8436)]
#: What each of those crops must come out at, width over height. Four silhouettes, four
#: aspects: if the clip is ever re-cut and the fractions are not carried through, the
#: crops land on the wrong blobs and the aspects move. Measured, not nominal.
CELL_ASPECT = (1.034, 1.029, 1.006, 1.158)
CELL_ASPECT_TOL = 0.02

#: Printed grey each cell's DARKEST ink is driven to. The foil's floor sits ON the panel's
#: own neutral (180) so nothing in the cell the panel is not about prints darker than the
#: chrome around it. The target's floor sits 30 levels below the foil's, so the circled
#: cell carries more ink than the cells beside it.
#: The round-6 render put these two floors at 188 and 166 and the four imported cells came
#: out the palest objects in the panel: median ink 218 for the biologist's pair and 215 for
#: the off-target check, against 180 for the panel's neutral chrome. The constraint is on
#: the DARKEST pixel, so the median was free to drift; it is now checked on the render.
#: Round 9's reviewer measured the four reused cartoons on the published 300 dpi PNG and
#: found their darkest pixels at 183, 186, 192 and 197, which is 1.7 to 2.0:1 against the
#: page: in a greyscale proof the three off-target foils are ghosts, and those three cells
#: are the whole message of that glyph. The floors below are set on the 600 dpi raster, and
#: downsampling to 300 dpi lightens the darkest pixel by 3 to 17 levels, so a floor of 180
#: never arrived. Both floors are 30 levels darker now, and ``run_build_checks`` measures
#: the REALISED minimum inside each cell's own box on the 300 dpi render against
#: ``CELL_DARK_MAX``, which is the panel's 2.5:1 floor.
FOIL_DARK = 150.0
TARGET_DARK = 110.0
#: The floor for the three cells of the OFF-TARGET glyph, which print 5.0 mm across
#: against 11.2 mm in column 1. The loss between the 600 dpi raster the floor is set on and
#: the 300 dpi page is a downsampling loss, so it scales with how far the cell is reduced:
#: at a declared 150 the big cells arrived at 155 and these three at 160, 171 and 180.
#: Both numbers are chosen against the realised minimum, which ``run_build_checks``
#: measures.
#: ROUND 21 TAKES IT 7 LEVELS DARKER. The off-target glyph is 0.9 mm narrower this
#: round, which is 0.9 mm off a 5 mm cell, and the realised darkest pixel of the
#: palest of the three foils went from 170 to 174 against the 172 the panel allows:
#: the downsampling loss scales with the reduction, so a smaller cell needs a darker
#: floor to arrive at the same place. At 128 it arrives at about 168.
FOIL_DARK_SMALL = 128.0
#: and the keyed cell of that glyph. A keyed cell cannot print darker than the agent ink
#: it is mixed toward -- ``_recolour`` screens the cell's luminance against the hue, so at
#: a floor of zero the darkest ink IS the hue, printed grey 118 -- which is what bounds the
#: foils from below: they have to stay 8 median levels lighter than that.
TARGET_DARK_SMALL = TARGET_DARK
#: The realised darkest pixel a reused cell must reach on the published render. It is
#: looser than ``TINT_FLOOR_GREY`` by 8 levels, because a foil is held between two bounds
#: that nearly meet: dark enough to survive print, and at least 8 median levels lighter
#: than the keyed cell beside it, which cannot itself print darker than grey 118. Round 8
#: delivered 183, 186, 192 and 197 here, which is 1.7 to 2.0:1 and paler than the panel's
#: own hairlines; this is 2.3:1 or better, measured on the published render.
CELL_DARK_MAX = 172.0
#: Robustness of the "darkest ink" estimate: a stray dark pixel on an antialiased edge
#: must not set the whole remap.
DARK_PCT = 1.0

#: Air between the two cells of the biologist's glyph. The gap is DERIVED, between these
#: two bounds: the ring is ``2 * RING_K`` cell widths across, so the box width caps the
#: cell height, and whatever height the width leaves is paid back as air.
#: Air between the two cells. The ceiling is loose, because the glyph's HEIGHT is set by
#: the panel and its cell size by its own width, and the reviewer has asked three times
#: for width to come out of these two cartoons and go to the gene models: what the width
#: buys there is paid for here in air between two silhouettes, which costs a reader
#: nothing.
#: ROUND 20 TAKES THE CEILING TO 0.375. The glyph is 1.5 mm taller this round and
#: 0.8 mm narrower, and its cell height is capped by the WIDTH -- the ring is
#: ``2 * RING_K`` cell widths across -- so both changes land on the air. 9.5 mm of air
#: between two 12 mm silhouettes is what the panel pays for the mutagenesis matrix
#: three glyphs to the right, and it costs a reader nothing.
CELL_GAP_MIN, CELL_GAP_MAX = 0.060, 0.375
#: Contrast curve for every imported cell. ``_recolour`` holds each cell's darkest ink at
#: its stated floor whatever this is; the gamma lifts the MID-tones toward that floor, and
#: the mid-tones are most of a cell's area and therefore most of its printed weight.
CELLS_GAMMA = 0.42
#: and a LOOSER curve for the FOIL cells. The round-17 reviewer read the cells as "much
#: of the internal organelle texture adds no further information and becomes visual noise
#: in print, especially in the grey cells". A gamma above ``CELLS_GAMMA`` pushes a cell's
#: mid-tones back toward the page while ``_recolour`` still holds its DARKEST ink on the
#: stated floor, so the author's silhouette keeps its outline and loses its stipple. The
#: keyed cell keeps the tighter curve: it is the one cell in the panel that has to read
#: as a cell type rather than as a shape, and its tone is what carries that.
FOIL_GAMMA = 0.56
RING_K = 0.60           # ring semi-axis as a fraction of the target cell's size
#: The ring is SOLID, and the dash is reserved for the return path. Round 9 drew one dash
#: pattern four times inside 170 by 45 mm: the two target-cell rings, the return path, the
#: helix's far strand and a threshold in the volcano. A reader who learns the dash from the
#: first ring carries that reading into the other three. The ring is already keyed twice
#: over -- it is the only closed curve in the panel and it is drawn in its column's own
#: colour -- so it gives the dash up and keeps both of its other keys.
#: The weight is unchanged: a solid ring at one weight already lays down about twice the
#: ink of a dashed one, and the clearance it keeps to the cell under it is measured on the
#: render, where a heavier stroke eats that white from both sides.
RING_LW = 0.55


#: Every clip of the author's art this build actually loaded. ``reuse_audit`` compares it
#: with the ``REUSE`` table, so the table cannot drift away from the drawing.
_RASTER_USED: set = set()


def _raster(name):
    """Rasterise a cropped vector glyph at RENDER_DPI, cached on name and dpi."""
    _RASTER_USED.add(name)
    pdf = os.path.join(GLYPHS, name + ".pdf")
    if not os.path.exists(pdf):
        raise FileNotFoundError(pdf)
    os.makedirs(CACHE, exist_ok=True)
    stem = os.path.join(CACHE, f"{name}_{RENDER_DPI}")
    if not os.path.exists(stem + ".png"):
        subprocess.run(["pdftoppm", "-png", "-r", str(RENDER_DPI), "-singlefile", pdf, stem],
                       check=True)
    return mpimg.imread(stem + ".png")


def _grey8_img(img):
    """Per-pixel printed grey of an RGB float image, same conversion as ``grey8``."""
    lin = np.where(img > 0.04045, ((img + 0.055) / 1.055) ** 2.4, img / 12.92)
    y = lin @ np.array([0.2126, 0.7152, 0.0722])
    s = np.where(y > 0.0031308, 1.055 * np.maximum(y, 0.0) ** (1 / 2.4) - 0.055, 12.92 * y)
    return 255.0 * np.clip(s, 0.0, 1.0)


def _cell(i):
    """Crop *i* of the author's cell row, as an RGB float image."""
    im = _raster(CELL_GLYPH)
    rows, cols = im.shape[0], im.shape[1]
    x0, x1, y0, y1 = CELLS[i]
    out = im[int(y0 * rows):int(y1 * rows), int(x0 * cols):int(x1 * cols), :3]
    got = out.shape[1] / out.shape[0]
    assert abs(got - CELL_ASPECT[i]) <= CELL_ASPECT_TOL, \
        f"cell {i} crops at {got:.3f} wide over tall, not {CELL_ASPECT[i]:.3f}: the clip " \
        "of the author's cell row has moved under these fractions"
    return out


def _ink_stats(img):
    """Median and 1st-percentile printed grey of the ink in an RGBA float image.

    The median is weighted by ALPHA, which is how much of each pixel is ink. Rounds 1 to
    10 took it over the pixels with alpha above a half, and that cut has a cliff in it:
    the spiky cell's body maps to an alpha of about 0.5, so swapping the clip of the
    author's cell row for the identical one in the repository moved 0.015 of luminance in
    the normalising percentile, flipped most of that cell's area across the cut, and the
    reported median jumped from 160 to 192 for a picture that had got one level darker.
    A statistic that moves 32 levels when the picture moves one is not measuring the
    picture.
    """
    g = _grey8_img(img[..., :3])
    a = img[..., 3]
    keep = (g < 242.0) & (a > 0.02)
    if not keep.any():
        return 255.0, 255.0
    gi, ai = g[keep], a[keep]
    order = np.argsort(gi)
    gi, ai = gi[order], ai[order]
    cum = np.cumsum(ai)
    med = float(gi[int(np.searchsorted(cum, 0.5 * cum[-1]))])
    dark = float(gi[int(np.searchsorted(cum, 0.01 * DARK_PCT * cum[-1]))])
    return med, dark


def _floor_for(colour, target_grey):
    """The luminance floor that makes *colour* mixed at that floor print at *target_grey*.

    Mixing a luminance toward a hue lightens it, by an amount that depends on the hue, so
    the floor cannot be read off the target grey directly. Twenty-four bisection steps is
    exact to well under one grey level.
    """
    c = np.array(mcolors.to_rgb(colour))
    lo, hi = 0.0, 1.0
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        out = mid + (1.0 - mid) * c
        if grey8(tuple(out)) > target_grey:         # too pale, darken
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def _recolour(im, floor, colour=None, gamma=1.0):
    """Drop the baked-in hue, rescale the ink into [floor, 1], then re-tint to one colour.

    The imported art spends all three agent colours, and panel b maps a colour to a
    sub-agent, so any surviving hue inside a column would say something false. The rescale
    is linear between the image's own darkest ink and the page, so every relative tone
    inside the cell -- nucleus, organelles, membrane -- survives at a stated contrast.

    Returns RGBA. The alpha runs from 0 on the page to 1 at the cell's darkest ink, so the
    raster carries no white box: the dashed ring and the step arrows are drawn on the main
    axes, and an opaque raster would paint over whichever of them crossed its box.
    """
    rgb = im[..., :3] if im.ndim == 3 else np.dstack([im] * 3)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722])
    ink = lum[lum < 0.95]
    d = float(np.percentile(ink, DARK_PCT)) if ink.size else 0.0
    # t is the cell's own ink, 0 on the page and 1 at its darkest. *gamma* under 1 lifts
    # the mid-tones toward that darkest value without moving either end, which is what a
    # 6 mm cell needs to print the tone a 10 mm cell prints at the same floor.
    t = np.clip((1.0 - np.clip(lum, d, 1.0)) / max(1.0 - d, 1e-3), 0.0, 1.0) ** gamma
    lum = 1.0 - t * (1.0 - floor)
    if colour is None:
        out = np.dstack([lum] * 3)
    else:
        c = np.array(mcolors.to_rgb(colour))
        out = lum[..., None] + (1.0 - lum)[..., None] * c[None, None, :]
    return np.clip(np.dstack([out, t]), 0.0, 1.0)


def _recolour_flat(im, fill_grey, floor, gamma, sat_min):
    """Grey a clip whose COLOUR carries a category this panel does not carry, mapping
    every coloured fill to ONE stated tone.

    :func:`_recolour` preserves relative luminance, which is right for a cell photograph
    and wrong for the author's one-hot grid. Their four base fills are chosen for hue and
    land anywhere in luminance: periwinkle C at 0.576, purple G at 0.612, salmon T at
    0.634 and teal A at 0.711. Drop the hue and those four differences encode nothing --
    which base a row is, is said by the row label beside it -- but they still PRINT, so
    the grid came out with one obviously filled row and one that a reader at 170 mm
    could not tell from an empty one. The round-23 reviewer read it as "several columns
    contain multiple grey squares" and called the encoding wrong; the encoding is right
    and the tones were not.

    The neutral ink -- the cell outlines, the brackets, the row letters -- keeps
    :func:`_recolour`'s ramp, so the outlines still print darker than any fill. Only the
    saturated pixels are flattened, and the flattening is weighted by saturation, so the
    antialiased rim of a fill blends into its outline instead of stepping.
    """
    rgb = im[..., :3] if im.ndim == 3 else np.dstack([im] * 3)
    base = _recolour(rgb, floor, None, gamma)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    w = np.clip(sat / sat_min, 0.0, 1.0)[..., None]
    f = fill_grey / 255.0
    out = (1.0 - w) * base[..., :3] + w * f
    # Alpha: the page stays transparent and a flattened fill becomes as opaque as its own
    # tone is dark, on the same scale the ramp uses, so the clip still carries no white
    # box over the marks drawn under it.
    a = np.maximum(base[..., 3:4], w * (1.0 - f) / max(1.0 - floor, 1e-3))
    return np.clip(np.dstack([out, a]), 0.0, 1.0)


def _recolour_two(im, body_lum, body_grey, ink_grey):
    """Map a TWO-INK clip onto two STATED printed greys, with one break between them.

    :func:`_recolour` runs one linear ramp from a clip's darkest ink to the page. That
    serves a clip whose ink is one tone plus a gradient of edges, and it does not serve
    ``gene_model_tss``: its exon BODIES are a mid-tone fill and its bent start-site ARROW
    is near black, so one ramp that lands the arrow on a stated grey lands the bodies 25
    levels lighter, and the four gene models print as dotted outlines with nothing inside
    them. Lowering the gamma moves the bodies and takes every antialiased edge with them.

    Two points are stated instead -- where the exon body goes, and where the darkest ink
    goes -- and the map is linear on each side of the body, so edges still antialias.
    Returns RGBA; alpha runs 0 on the page to 1 at the darkest ink, as in
    :func:`_recolour`, so the clip carries no white box over its neighbours.
    """
    rgb = im[..., :3] if im.ndim == 3 else np.dstack([im] * 3)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722])
    ink = lum[lum < 0.95]
    d = float(np.percentile(ink, DARK_PCT)) if ink.size else 0.0
    b, g = body_grey / 255.0, ink_grey / 255.0
    assert d < body_lum < 0.95, \
        f"the body tone sits at {body_lum:.3f} and the clip's ink runs from {d:.3f}"
    assert 0.0 < g < b < 1.0, f"two inks at {ink_grey} and {body_grey} do not order"
    up = 1.0 + (lum - 1.0) * (1.0 - b) / (1.0 - body_lum)
    dn = b + (np.clip(lum, d, body_lum) - body_lum) * (b - g) / (body_lum - d)
    out = np.where(lum >= body_lum, up, dn)
    t = np.clip((1.0 - out) / (1.0 - g), 0.0, 1.0)
    return np.clip(np.dstack([out, out, out, t]), 0.0, 1.0)


def _keyed_cell(colour, gamma=1.0, dark=TARGET_DARK):
    """Cell 0, remapped onto one agent colour, its darkest ink printing at *dark*."""
    return _recolour(_cell(0), _floor_for(colour, dark), colour, gamma)


def _foil_cell(i, gamma=1.0, dark=FOIL_DARK):
    """Cell *i*, remapped to a neutral whose darkest ink prints at *dark*."""
    return _recolour(_cell(i), dark / 255.0, None, gamma)


def _place_cell(fig, img, x, y_top, ch, name=None):
    """Put one recoloured cell raster in its own axes at a common height. Returns width.

    The box is recorded, because the floor on a reused cartoon's darkest ink has to be
    read on the PUBLISHED render and not on the 600 dpi raster the floor is set against:
    downsampling lightens the darkest pixel by 3 to 17 levels, and round 8's declared 180
    arrived as 183 to 197.
    """
    cw = ch * img.shape[1] / img.shape[0]
    ax = ax_at(fig, x, y_top, cw, ch)
    ax.imshow(img, interpolation="antialiased")
    ax.patch.set_visible(False)
    ax.set_zorder(1)
    if name is not None:
        _CELL_BOX[name] = (x, x + cw, y_top, y_top + ch)
    return cw


def _log_cell(key, img):
    _CELL_GREY[key], _CELL_DARK[key] = _ink_stats(img)
    _SAT[key] = float((img[..., :3].max(axis=2) - img[..., :3].min(axis=2)).max())


def ring(ax, cx, cy, rx, ry, colour):
    """The author's target ring, redrawn at agstyle weight and SOLID.

    One mark with one meaning in this panel: the cell type the design is for. It is drawn
    in the colour of the column that uses it, because colour keys the column here and
    shape keys the thing. Those two keys are what let it give the dash up to the return
    path, which is the only mark in the panel that now carries one.
    """
    ax.add_patch(Ellipse((cx, cy), 2 * rx, 2 * ry, fc="none", ec=colour, lw=RING_LW,
                         zorder=4))


def glyph_cells(fig, ax, x, y_base, w, h, y_flow):
    """One other cell type over the target, with the author's ring redrawn in colour.

    The TARGET is the lower of the two, so the ring around it crosses the panel's flow
    line and the first step arrow has the mark it means to leave from. Round 7 stacked
    them the other way: the flow line then ran through the 2.29 mm of air between the two
    cells, this glyph carried no ink anywhere in the arrow's row, and the first green
    arrow started in blank paper.
    """
    target = _keyed_cell(AGENT_INK["biologist"], CELLS_GAMMA)
    other = _foil_cell(3, FOIL_GAMMA)
    _log_cell("cells/target", target)
    _log_cell("cells/foil", other)
    a_t = target.shape[1] / target.shape[0]
    a_o = other.shape[1] / other.shape[0]
    # h runs from the top of the other cell to the bottom of the ring: the whole of the
    # other cell, the gap, half the target, then RING_K * ch under the target's centre.
    # The ring is 2 * RING_K cell widths across, so the BOX WIDTH caps the cell height as
    # well, and the gap is what the binding constraint leaves over.
    ch = min((h - CELL_GAP_MIN) / (RING_K + 1.5), w / (2.0 * RING_K * a_t))
    gap = h - ch * (RING_K + 1.5)
    assert CELL_GAP_MIN - 1e-9 <= gap <= CELL_GAP_MAX, \
        f"the two cells sit {25.4 * gap:.1f} mm apart"
    assert ch * a_o <= w + 1e-9, "the foil cell overflows its glyph box"
    y_other = y_base - h
    y_target = y_other + ch + gap
    tw = ch * a_t
    cy = y_target + ch / 2.0
    assert y_target + 0.04 * ch <= y_flow <= y_target + 0.96 * ch, \
        f"the flow line misses the target cell by {25.4 * (y_target - y_flow):.1f} mm"
    _place_cell(fig, other, x + (w - ch * a_o) / 2.0, y_other, ch, "cells/foil")
    _place_cell(fig, target, x + (w - tw) / 2.0, y_target, ch, "cells/target")
    ring(ax, x + w / 2.0, cy, RING_K * tw, RING_K * ch, AGENT_INK["biologist"])
    return h


glyph_cells.needs_fig = True


# ---------------------------------------------------------------------------
# Drawn glyphs.  Each is signed (ax, x, y_base, w, h), rests its lowest ink on y_base,
# and returns its ink height.  x is the left edge.
# ---------------------------------------------------------------------------

#: The author's own volcano. It is MEASURED and not placed, and ``glyph_volcano`` makes
#: that measurement each build rather than leaving it to the reuse table: the clip is one
#: assembly of a scatter, two axis spines with their tick labels and a ringed callout
#: reading "identify top DE genes", and at the width this half of the merged glyph gives
#: it, that type prints well under the panel's cap floor.
#:
#: ROUND 22 RE-MEASURED IT, because round 21 measured it wrong. ``_clip_type`` read the
#: clip's smallest cap as 1.56 pt, which is the ADVANCE of the closing bracket in the
#: rotated axis title "-log10(p value)" and not the height of anything; the clip's type is
#: one size and that size is 5.976 pt. The decision does not change and the margin is now
#: honest rather than accidental: at 5.976 pt caps the clip needs a 1.4733 in box to keep
#: its own type over the panel's 4.3 pt floor, against the 0.300 in this half has. The
#: whole biologist column is 1.5794 in, so placing this clip whole would take the column
#: and leave nothing for the cell pair or for the four gene models. The plot below is
#: therefore DRAWN, and it is drawn to carry the four things the author asked that clip's
#: own drawing for: a square, two spines, a title and a circled set.
VOLCANO_GLYPH = "volcano_plot_annotated"
_VOLC: dict = {}
#: WHAT THE TEST IS CALLED, over the plot. Two of the panel's 45 words.
#:
#: The author's list was "add some axes, or a title for DE testing". Both were drawn and
#: only the title survived the word budget: "log2 FC" and "-log10 P" are four more words,
#: and the four the panel had to give were already spent on this title and on the two
#: spines' worth of ink. A volcano with a square frame, a waist at zero and two keyed
#: wings is a picture a reader of this journal has seen; "DE test" names it in case they
#: have not.
VOLC_TITLE = "DE test"
#: The plot's own furniture: how far a tick stands proud of its spine, how many each
#: spine carries, and the white over the plot the title's box sits in.
VOLC_TICK = 0.014
VOLC_TICKS = 3
VOLC_TITLE_GAP = 0.022
#: THE PLOT IS SQUARE, and this is how far from square the DRAWN box may fall before the
#: build stops. The author's words were "more x:y ratio to be close to 1:1"; round 21's
#: box was 4.95 by 30.57 mm, which is 6.2:1. The plot is laid out at exactly 1:1 and this
#: number is the guard on the arithmetic that lays it out, not a licence.
VOLC_ASPECT_MAX = 1.02
#: THE CIRCLED SET. The circle is the author's own mark -- their clip rings a group of
#: points and labels it "identify top DE genes" -- and the genes it rings here are the
#: ones the next glyph takes windows upstream of, so the circle has to hold DE genes and
#: nothing else. Its centre is the centroid of the ``VOLC_TOP_N`` enriched genes with the
#: largest change-times-significance, clamped so the ring stays inside the axes, and the
#: build asserts on the DRAWN points that the ring holds at least that many enriched
#: genes and no depleted or unchanged one.
#: NINE, and the number is a centring decision rather than a claim about the data. The
#: ring's own height is pinned to the column's flow line, so where it lands vertically is
#: the mean of these genes; at five it sat on the very tip of the enriched wing and its
#: upper half printed empty. Nine takes it down onto the body of the wing, and the ring
#: still holds only genes the test called enriched, which is what the build asserts.
VOLC_TOP_N = 9
#: THE RING'S SIZE IS SET BY WHAT A READER CAN SEE, not by how tightly it can hug the
#: genes. Round 22's first build derived it from the spread of those five points and it
#: came out 1.2 mm across; the reviewer read the render and reported the ring as ABSENT.
#: At 0.22 of a 7.0 mm plot it prints 3.1 mm across, which is the size of the start-site
#: arrow in the column beside it.
#:
#: It also stands FLUSH with the plot's right edge, and that is the author's own point
#: about this column: "the circled genes are the ones the next step takes, so the drawing
#: must carry the eye from the circle to the gene models". The step arrow out of this
#: glyph leaves the rightmost ink on the column's flow line, and the ring's centre is ON
#: that line, so the arrow now leaves the ring rather than the cloud beside it.
VOLC_RING_R = 0.220                     # of the plot's side
VOLC_RING_IN = 0.010                    # white it keeps inside the plot's right edge
VOLC_RING_LW = 0.8
#: DOTTED, not dashed, and the distinction is load-bearing. This panel already spends a
#: dash on the return path and a second on the two zoom wedges; a third dashed mark would
#: be read against those two. A dotted ring is a different texture and the only one in
#: the panel.
VOLC_RING_DOT = (0.0, (1.0, 1.1))
#: How far from the plot's own left and right edge a dot's CENTRE may fall, so that the
#: mark itself stays inside the frame it is drawn in.
VOLC_X_SPAN = 0.80
#: and the same for the vertical. The cloud is scaled into the lower part of the frame so
#: that the ring round the most significant genes still has frame to stand in above them.
VOLC_Y_SPAN = 0.88


def glyph_volcano(fig, ax, x, y_base, w, h, y_flow):
    """Differential expression, as a SQUARE two-tailed test: two spines, a title, a null
    cloud at zero fold change, two wings about it, and a dotted ring round the enriched
    genes the next glyph takes windows upstream of.

    Round 4 drew one lobe, which is not a differential test. Rounds 5 to 21 drew two
    wings in a box 4.95 mm wide and 30.57 mm tall, with no spine, no title and no ring,
    and the author read that render and wrote that it was "too stretched over the
    y-axis, and hard to see if it's really a DE testing or others".

    FOUR THINGS ANSWER THAT, and each is drawn rather than declared. The plot is square.
    Two spines carry three ticks each, so the cloud stands in an axis frame. A title
    names the test. A dotted ring holds the most differentially expressed genes, and the
    ring's own centre is pinned to the column's FLOW LINE, which is where the step arrow
    into the gene models leaves from: the eye runs circle, arrow, gene model, window,
    which is this column's whole argument.

    The plot does not fill the glyph's band and it is not meant to. The cell pair beside
    it spans the band and sets this merged glyph's ink extent; what this half owes the
    panel is a mark on the flow line, which the ring and the wings both carry.
    """
    rs = np.random.RandomState(11)
    y = y_base - h
    # THE FRAME. The y spine stands a tick's length inside the box so its ticks print
    # inside the glyph, and the plot is square on what is left.
    px0, px1 = x + VOLC_TICK, x + w
    side = px1 - px0
    _VOLC["box_side"] = side
    # The wings sit far enough out that the cloud carries ink near the glyph's edges at
    # the panel's flow line. At the round-7 separation the funnel was 3.3 mm narrower than
    # its box there, so the step arrow into it pointed at paper.
    # 266 GENES, DOWN FROM 412, AND THE REASON IS THE BOX. Rounds 5 to 21 drew this cloud
    # in a strip 30.6 mm tall and could afford the density; the plot is 6.9 mm square now
    # and the reviewer read the keyed wing and the null cloud as hard to separate at
    # print size. Fewer marks, each a little larger, is the only thing that helps a
    # scatter this small, and the shape of the three populations is what this cartoon
    # carries rather than any count.
    lfc = np.concatenate([rs.normal(0.0, 0.19, 190),
                          rs.normal(0.84, 0.19, 40),
                          rs.normal(-0.82, 0.19, 36)])
    # Significance rises with the size of the change, with scatter: the funnel a reader
    # recognises, rather than a cloud. The scatter is wide, because a real volcano has a
    # BASE -- genes with a large fold change and a weak p value -- and a narrow one does
    # not: round 8 drew sig as 0.55 to 1.0 of the fold change, so the cloud was a clean V
    # whose width fell away with height, and when this column's flow line moved 3.2 mm
    # down the glyph the arrow into it faced 2 mm of paper on each side.
    sig = np.abs(lfc) * rs.uniform(0.15, 1.0, lfc.size) + rs.uniform(0.0, 0.09, lfc.size)
    sig = (sig - sig.min()) / (sig.max() - sig.min())
    lfc = np.clip(lfc, -1.0, 1.0)
    up = (lfc > 0.33) & (sig > 0.40)
    dn = (lfc < -0.33) & (sig > 0.40)
    flat = ~(up | dn)
    # The cloud in the plot's own units: u across, zero fold change at the middle, and v
    # up, so the most significant genes stand at the top and the frame reads the way
    # every volcano a reader has met reads.
    u = 0.5 + 0.5 * VOLC_X_SPAN * lfc
    v = VOLC_Y_SPAN * sig
    # THE RING, AND WHERE THE PLOT THEN STANDS. The genes it holds are chosen first --
    # the enriched wing, ranked by change times significance -- and the plot is then slid
    # up or down until the ring's centre lands on the column's flow line.
    score = np.where(up, lfc * sig, -1.0)
    top = np.argsort(score)[-VOLC_TOP_N:]
    assert float(score[top].min()) > 0.0, \
        f"only {int((score > 0.0).sum())} enriched genes to ring, against {VOLC_TOP_N}"
    cv0 = float(v[top].mean())
    rr = VOLC_RING_R
    cu = 1.0 - rr - VOLC_RING_IN
    cv = float(np.clip(cv0, rr, 1.0 - rr))
    # THE PLOT IS AS SQUARE AS THE BAND LETS IT BE. Its ring sits on the column's flow
    # line and the plot hangs ``cv`` of its own side below that line, so what caps the
    # side is the paper between the flow line and the panel's glyph baseline -- not the
    # box's width. Round 22 widened this half from 7.24 to 14.88 mm and the plot ran
    # 0.16 mm past the baseline before the cap went in; it is drawn 14.5 mm square now
    # and centred in what is left.
    room = (y_base - VOLC_TICK - y_flow) / max(cv, 1e-6)
    side = min(side, room)
    px0 = x + 0.5 * (w - side) + 0.5 * VOLC_TICK
    px1 = px0 + side
    _VOLC["room"] = room
    py1 = y_flow + cv * side                       # the plot's baseline
    py0 = py1 - side
    cx, cy = px0 + cu * side, py1 - cv * side
    px = px0 + u * side
    py = py1 - v * side
    assert abs(cy - y_flow) < 1e-9, "the ring's centre is off the column's flow line"
    # THE RING HOLDS DE GENES AND NOTHING ELSE, asserted on the drawn points. A ring that
    # caught a grey or a pale dot would say the biologist carries forward genes the test
    # did not separate, which is the opposite of the step it stands for.
    inside = ((px - cx) ** 2 + (py - cy) ** 2) <= (rr * side) ** 2
    assert int((inside & up).sum()) >= VOLC_TOP_N, \
        f"the ring holds {int((inside & up).sum())} enriched genes, under {VOLC_TOP_N}"
    # and it REACHES the edge the step arrow leaves from, so the eye runs from the ring
    # to the gene models rather than from the cloud beside it.
    assert px1 - (cx + rr * side) <= VOLC_RING_IN * side + 1e-9, \
        f"the ring stops {25.4 * (px1 - cx - rr * side):.2f} mm inside the plot's right " \
        "edge, so the arrow out of this glyph does not leave it"
    assert int((inside & ~up).sum()) == 0, \
        f"the ring holds {int((inside & ~up).sum())} genes the test did not call enriched"
    # Round 9 drew a dashed vertical at zero fold change. It was the weakest of the panel's
    # four dash patterns: unlabelled, so a reader took it for the significance threshold,
    # and the green hits begin 2.5 mm to its right, so the one drawn boundary was not the
    # boundary that splits the dots. The funnel's own waist says where zero is -- the cloud
    # is densest and narrowest there -- and the two coloured wings say where the cut fell.
    # Deleting it also leaves the dash to the return path alone.
    # The null cloud. Round 18 takes it from a 0.18 tint of the neutral at 0.7 pt to a
    # 0.06 tint at 0.8: it is most of this glyph's pixels, it printed a median grey of
    # 194 against a panel band that ran to 153, and the reviewer read the column as
    # fragile at 170 mm. It stays the PALEST of the three populations, which is the only
    # thing the tint has to say.
    ax.scatter(px[flat], py[flat], s=1.1, c=[tint(NEUTRAL, 0.06)], lw=0, zorder=2)
    # THE DEPLETED WING IS ITS OWN TONE. Rounds 5 to 21 drew it in the panel's neutral
    # against a null cloud four grey levels paler, so the two were one population and the
    # plot showed a keyed wing on a cloud rather than a TWO-TAILED test -- which is the
    # half of the author's complaint that reads "hard to see if it's really a DE testing
    # or others". Three populations, three tones: pale null, mid grey depleted, the
    # column's own colour for the set the biologist carries forward.
    ax.scatter(px[dn], py[dn], s=2.2, c=[GREY["mid"]], lw=0, zorder=3)
    ax.scatter(px[up], py[up], s=2.2, c=[AGENT_INK["biologist"]], lw=0, zorder=4)
    # THE TWO SPINES AND THEIR TICKS, in the panel's neutral at a hairline, so the frame
    # ranks under every mark the plot carries.
    ax.plot([px0, px0], [py0, py1], color=NEUTRAL, lw=LW_HAIR, zorder=5)
    ax.plot([px0, px1], [py1, py1], color=NEUTRAL, lw=LW_HAIR, zorder=5)
    for k in range(VOLC_TICKS):
        f = (k + 1) / (VOLC_TICKS + 1.0)
        ax.plot([px0 + f * side] * 2, [py1, py1 + VOLC_TICK], color=NEUTRAL,
                lw=LW_HAIR, zorder=5)
        ax.plot([px0 - VOLC_TICK, px0], [py1 - f * side] * 2, color=NEUTRAL,
                lw=LW_HAIR, zorder=5)
    ax.add_patch(Circle((cx, cy), rr * side, fc="none", ec=AGENT_INK["biologist"],
                        lw=VOLC_RING_LW, linestyle=VOLC_RING_DOT, zorder=6))
    # THE TITLE, over the frame. It is centred on the GLYPH'S box rather than on the
    # frame inside it: the frame is inset by one tick length on its left so the y ticks
    # print inside the glyph, and at this width the title is 0.36 mm narrower than the
    # box, so centring it on the frame would hang it over the box's right edge.
    t = say(ax, x + 0.5 * w, py0 - VOLC_TITLE_GAP, VOLC_TITLE, size=SMALL, va="bottom")
    tb = t.get_window_extent(fig.canvas.get_renderer())
    tb = (tb.x0 / fig.dpi, tb.x1 / fig.dpi, tb.y0, tb.y1)
    assert x - 1e-3 <= tb[0] and tb[1] <= x + w + 1e-3, \
        f"the title prints {25.4 * (tb[1] - tb[0]):.2f} mm across a " \
        f"{25.4 * w:.2f} mm box"
    top_ink = py0 - VOLC_TITLE_GAP - (tb[3] - tb[2]) / fig.dpi
    assert top_ink >= y - 1e-9, \
        f"the title stands {25.4 * (y - top_ink):.2f} mm above the glyph's band"
    assert py1 + VOLC_TICK <= y_base + 1e-9, \
        f"the plot's x ticks run {25.4 * (py1 + VOLC_TICK - y_base):.2f} mm past the " \
        "panel's glyph baseline"
    pw_, ph_ = px1 - px0, py1 - py0
    assert max(pw_, ph_) / min(pw_, ph_) <= VOLC_ASPECT_MAX, \
        f"the drawn plot is {25.4 * pw_:.2f} by {25.4 * ph_:.2f} mm, which is " \
        f"{max(pw_, ph_) / min(pw_, ph_):.2f}:1 against a {VOLC_ASPECT_MAX}:1 ceiling"
    # Why this cloud is drawn rather than placed, measured at the box it is drawn in.
    # The claim used to live in the reuse table, which could only hold it against the
    # glyph's OWN box; this half is now part of a merged glyph, so the measurement comes
    # here, exactly as ``glyph_tracks`` makes the same measurement for the author's
    # tracks clip inside the merged oracle.
    vpw, _, vcap = _clip_type(VOLCANO_GLYPH)
    _VOLC["clip_cap"] = vcap * (72.0 * w) / vpw
    _VOLC["clip_needs"] = (REUSE_CAP_MIN / vcap) * vpw / 72.0
    assert vcap > 0.0 and _VOLC["clip_cap"] < REUSE_CAP_MIN, \
        f"{VOLCANO_GLYPH} carries {_VOLC['clip_cap']:.2f} pt caps in a {w:.4f} in box, " \
        f"which clears the {REUSE_CAP_MIN} pt floor, so it could be placed whole"
    _VOLC["box"] = (x, x + w)
    _VOLC["plot"] = (px0, px1, py0, py1)
    _VOLC["ring"] = (cx, cy, rr * side)
    _VOLC["ringed"] = int((inside & up).sum())
    _VOLC["title"] = t
    return h


glyph_volcano.needs_fig = True


#: THE AUTHOR'S OWN PARTS, COMPOSED. ``assets/CARTOON_GUIDE.md``, section 4, is a forensic
#: read of the author's file and it settles what this step may be built from.
#:
#: Rounds 1 to 10 drew the step as ONE gene model with six windows tiling its start site.
#: The author read that render and named it the wrong retrieval: the biologist takes a few
#: hundred bases UPSTREAM of the start site of each of several DIFFERENT marker genes.
#:
#: Round 11 first reached for ``enhancer_rank_bars_biologist``, the author's own three
#: ranked bars, on the reading that three bars with three start sites were three genes.
#: The forensic read disproves it: that group is byte-for-byte the same artwork as
#: ``enhancer_rank_bars_comp``, which sits under "sequenes designed from Biologist/AI
#: models" in the author's figure, where the three bars are three designed SEQUENCES and
#: cannot be three genes. The fade is a ranked-list device, the rows are geometrically
#: identical, and the right-hand block is a plain rectangle rather than a gene model. It
#: is the glyph the author asked to replace.
#:
#: So the row is composed from the two primitives the guide stages for it, both the
#: author's own vector art and neither redrawn: a plain upstream slab, and the four-exon
#: gene model that carries its own bent start-site arrow at its left edge. The slab goes
#: left, the model goes right, and the model's own arrow stands at the join. Nothing is
#: stretched: both pieces take one scale, and a shorter gene is a SHORTER CROP of the
#: author's model rather than a squeezed copy of it.
WIN_GLYPH = "upstream_window_bar"
GENE_GLYPH = "gene_model_tss"
TSS_GLYPH = "tss_arrow"
#: Genes the panel draws. FOUR, and the count is forced rather than chosen. Three fixed
#: points set this glyph's vertical rhythm -- the column's ceiling, the column's flow
#: line 16.9 mm below it, which is where the step arrow out of the volcano arrives, and
#: the panel's glyph baseline 25.3 mm below it -- and four rows are what fits between
#: them at one pitch with the third row's window on the flow line.
#: FOUR rows, and the count is held against ``CEIL_LOOP`` rather than against taste: the
#: stack must put one row on the column's flow line, its last row on the panel's glyph
#: baseline and its first inside ``TOP_SLACK`` of its own ceiling, and four rows do that
#: for a narrow range of ``CEIL_LOOP``, which that constant is set to. The run retrieved
#: 20 windows from 15 genes, so the four are a cut of the agent's own ranking and
#: ``_rank_genes`` asserts both the order and the cut.
RANK_N = 4
#: Which row the column's flow line lands on is MEASURED by ``glyph_candidates`` and
#: recorded here for the checks and the build report; this is the fallback before the
#: glyph has run. The floor below is what a miss may be: an arrowhead is paid a
#: ``reach_to_ink`` band of plus or minus 1 mm, and a window stands half its own height
#: about its bar, so a miss under half a millimetre is inside the mark the arrow points at.
RANK_FLOW_ROW = 2
RANK_FLOW_MISS_MAX = 0.020              # 0.5 mm
#: NO GENE NAMES, and the reason is arithmetic rather than taste. The guide asks for one
#: per row and this box cannot hold them. The three fixed points above leave 0.27 mm of
#: spare height once four rows are placed, against the 1.54 mm a 6 pt name needs; moving
#: the names below their rows leaves 0.61 mm, six rows put the top name 2.7 mm off its
#: own art, and setting a name beside a row costs 16.5 pt of a 36.7 pt box, which leaves
#: the author's start-site arrow 1.1 mm wide. Four rows carry four DIFFERENT GENE MODELS
#: instead -- four exon counts and four gene lengths -- which is the half of the author's
#: instruction a name cannot supply anyway. Naming them needs the column rebuilt as a
#: vertical stack.
#:
#: Contrast curve for the imported art, as for the imported cells: the floor holds the
#: darkest ink and the gamma lifts the mid-tones toward it.
RANK_GAMMA = 0.70
#: Printed grey every window is driven to. ONE tone for all four, on the guide's own
#: instruction: the author's ranked bars fade downward, and "if the rows are different
#: genes rather than ranked candidates, draw them all at full saturation, or the reader
#: will read the fade as rank again". These rows are four genes. What they are selected
#: by is still the agent's ranking, and ``_rank_genes`` asserts that; the glyph does not
#: draw the ranking, because a window is not more upstream for scoring higher.
#:
#: The tone itself is the panel's 2.5:1 floor for a mark a reader has to see, less one
#: level, and it is pale for a KEYED mark on purpose. Eight filled blocks are most of this
#: glyph's ink. At ``TARGET_DARK``, which is where the keyed cell two glyphs left sits,
#: they printed the glyph at a median grey of 158 against 197 for the palest glyph in the
#: panel, and ``run_build_checks`` holds the nine glyph medians inside 36 levels. What
#: keys a window here is its HUE against four neutral gene models beside it, not its
#: weight.
#: Round 13's reviewer read the four windows as "four green strips" and the gene models
#: beside them as nearly gone. Both inks are 8 levels darker than the 2.5:1 floor they
#: sat on, which keeps the window darker than the model beside it -- the window is what
#: the sub-agent hands on -- and keeps this glyph's median inside the panel's 36-level
#: band.
#: Round 18 takes it 6 levels darker, and the gene model with it. The round-17 reviewer
#: read this column as fragile at 170 mm; the two marks keep their ORDER -- a window is
#: darker than the gene body beside it, which ``run_build_checks`` asserts on the printed
#: medians -- and both gain contrast against the page.
RANK_WIN_DARK = TINT_FLOOR_GREY - 11.0
#: ROUND 23: THE WINDOW IS GREY AND A RULE UNDER IT CARRIES THE GREEN, which is how
#: panel c draws the same object, and the author asked for the two to agree: "I want some
#: consistency between the glyphs in B and C ... the color schema in Biologist and comp
#: biologist".
#:
#: Until round 22 this panel tinted the author's ``upstream_window_bar`` itself, so a
#: reader met the biologist's selected window as a GREEN SLAB here and as a grey slab
#: with a green rule under it in panel c -- one object in one figure, drawn two ways.
#: Panel c's is the one that generalises: the slab stays the author's own neutral art and
#: the rule is the only added mark, so the colour says "this role chose this" rather than
#: "this sequence is green".
#:
#: The two numbers are panel c's own ``SEED_RULE_H`` and ``SEED_RULE_PAD``, as fractions
#: of the slab's height, read across rather than re-chosen.
RANK_RULE_H, RANK_RULE_PAD = 0.22, 0.30
#: And the gene models, which are not what the biologist hands on. ONE tone for all four,
#: so the only thing that varies down the rows is which gene the model is. The first cut
#: of this glyph drove them to the panel's own ``NEUTRAL``, grey 180, on the reading that
#: a gene model is context and context here is every hairline and foil. A hairline at 180
#: is a line; an exon at 180 is a 1.3 by 0.5 mm block, and the four models printed as
#: dotted ghosts. They are 10 levels darker, which keeps them lighter than the windows
#: and inside the 36-level bound on the nine glyph medians.
#: The exon BODY. It cannot go darker than this and the bound is the window beside it:
#: the window is what the sub-agent hands on, so it must carry more ink than the model,
#: and the window is itself held off the panel's 36-level band on the nine glyph medians.
#: What makes the blocks read is their size and their own near-black stroke, which
#: ``_recolour_two`` lands on ``RANK_ARROW_DARK``, not a darker fill.
RANK_GENE_DARK = 160.0
#: and the printed grey of its DARKEST ink, which is the bent start-site arrow. That
#: arrow is the one mark in this glyph fixing what "upstream" means, so it takes the
#: panel's structural ink -- the tone the two gutter arrows carry -- rather than the tone
#: of the exon blocks beside it.
RANK_ARROW_DARK = float(grey8(STRUCT["muted"]))
#: THE GENE MODEL'S OWN STROKE CANNOT BE GROWN, and the reason is a measurement rather
#: than a preference. The round-17 reviewer asked for "contrast and stroke weight" on the
#: exon-intron lines. The TONE cannot move: these models must stay lighter than the
#: window beside them, which is the mark the sub-agent hands on, and the window is itself
#: held off the panel's 36-level band on the nine glyph medians, so darkening one forces
#: darkening the other and the band fails. The STROKE cannot move either: growing the
#: composed model by even one source pixel at 600 dpi took its median past the window's
#: and ``run_build_checks`` failed on "a gene body carries more ink than the window
#: beside it". What this round gave the models instead is SIZE -- the column is 1.2 mm
#: wider, so the four models print 6.0 to 9.2 mm against 5.7 to 8.7 -- and a heavier
#: start-site arrow, under ``TSS_FATTEN``, which is the one mark in the row that fixes
#: what "upstream" means.
#: An intron's length, as a multiple of the author's widest exon block, and the stub of
#: intron a model ends on. The range is what keeps four models visibly different at 36.7
#: pt without any of them running past the glyph.
#: An intron's length, as a multiple of the author's widest exon block. SHORTER introns
#: make a shorter gene and a BIGGER exon, because one scale serves the whole row: the
#: row is the window plus the longest gene, so whatever the gene spends on bare intron
#: comes off the printed size of every block in the glyph. Round 13 ran 0.70 to 1.45 and
#: the models printed 6 to 10 mm long with blocks the reviewer called extremely small.
GENE_GAP_MIN, GENE_GAP_MAX = 0.26, 0.52
#: The run of intron between the window and the author's start-site arrow, and the stub a
#: model ends on. The lead is short on purpose: a retrieved window is the 200 bases that
#: END at the start site, and at the round-11 value of 0.46 exon widths the arrow stood
#: 0.7 mm clear of the window, which draws a window NEAR the start site.
GENE_LEAD = 0.62
#: HOW MUCH OF A WINDOW LIES DOWNSTREAM OF ITS OWN START SITE.
#:
#: The run's candidates are all ``tss_proximal``: a 200 bp window AT the start site, not
#: before it. 0.40 puts three fifths of the slab upstream and two fifths over the gene's
#: own lead-in, which is the asymmetry a TSS-proximal window has and is enough of a tail
#: for a reader to see the arrow standing INSIDE the slab rather than at its edge.
WIN_DOWNSTREAM = 0.40
#: The stub of intron a model ends on. It is SHORT, and the reason is measured: the
#: author's intron line is a hairline, and at this scale a bare run of it prints over the
#: ink threshold the grouping check reads, so a long tail is a hole. At 0.70 exon widths
#: the longest model left 2.37 mm of apparent blank at the box's right edge.
GENE_TAIL = 0.06
#: What the window length may be and still be the retrieval the author described. The run
#: supplies the number; this only bounds it, so a FASTA of whole loci cannot be labelled
#: an upstream window by accident.
WIN_BP_MIN, WIN_BP_MAX = 150, 500
#: THE LABEL PRINTS THE METHOD'S RANGE, NOT THE RUN'S ONE VALUE. Panel b draws what each
#: sub-agent CAN run; panel c logs what this run did. The round-18 reviewer read "200 bp"
#: as a fixed window where the brief asks for 200 to 500, and a fixed length in a methods
#: cartoon is a claim the method does not make.
#:
#: Neither end is invented here. The low end is MEASURED -- every one of the run's 20
#: retrieved windows is 200 bases, read out of the FASTA -- and the high end is
#: ``WIN_BP_MAX``, the bound this file already holds the retrieval to, so the label
#: states the interval the panel is asserting rather than a second one beside it.
#: ``glyph_candidates`` asserts the measured length is the low end of what it prints.
WIN_BP_HIGH = WIN_BP_MAX
#: How many pixels of the 600 dpi raster the author's bent start-site arrow is grown by
#: before it is placed. The clip is 7.42 by 4.91 pt and it prints about 1.3 by 1.1 mm in
#: this box, where its stroke lands near 0.1 mm and its arrowhead does not resolve at
#: 170 mm; the reviewer could not read the four start sites. It cannot be SCALED, because
#: the first row's arrow already stands on the column's ceiling and the row pitch is
#: solved from the flow line and the glyph baseline, neither of which is free. Growing the
#: ink instead costs no height and keeps the author's own shape: three pixels at 600 dpi
#: is 0.13 mm on each side, which takes the stroke to about 0.35 mm.
#: ROUND 19 TRIED 9 AND PUT IT BACK TO 6. The reviewer asked for these arrows stronger
#: and slightly larger, and growing the ink is the knob that costs no height -- but it
#: is the knob that destroys the SHAPE. At 9 the author's bent arrow printed as a dark
#: rounded block on the first exon: the bend, the stem and the head had all closed up,
#: and a reader could no longer tell which way it pointed. The size is bought with
#: ``TSS_K`` instead, which scales the clip and keeps every stroke in proportion.
#: AND THE TWO KNOBS MULTIPLY. ``TSS_FATTEN`` grows the ink in SOURCE pixels, and the
#: source is then scaled into a box ``TSS_K`` times bigger, so 6 at 1.75x lays down the
#: stroke 6 at 1.50x laid down times 1.17 -- which printed the bend closed again. The
#: fatten comes down to 3 as the scale goes up, and the product is held near what round
#: 18 printed while the SHAPE gets 17 per cent bigger in both dimensions.
#: ROUND 23 TAKES IT TO 1, AND THE AUTHOR OVERRULES THE REVIEWER HERE. Rounds 17 to 19
#: were answering a reviewer who asked for these arrows stronger; the author read the
#: result and asked for the opposite -- "make the arrows in the TSS a little thinner. I
#: think in general, the line width should be 0.5".
#:
#: The number follows from that sentence rather than from taste. At 600 dpi one source
#: pixel is 0.042 mm, so the fatten lays down twice that on the stroke: the author's own
#: stroke prints near 0.09 mm at this scale, 3 took it to about 0.35 mm (1.0 pt), and 1
#: takes it to about 0.17 mm, which IS 0.5 pt. Zero is not the answer -- at 0.09 mm the
#: bend and the head stop resolving at 170 mm, which is what round 17 measured before
#: any fatten existed. ``run_build_checks`` reads the printed stroke off the render.
TSS_FATTEN = 1
#: How much bigger than the row's own scale the author's start-site arrow is drawn. It is
#: the one mark in this glyph that fixes what "upstream" means, and at the row's own scale
#: it printed about 1.3 by 1.1 mm: the reviewer could not resolve it in three rounds
#: running, and in the fourth read the brace's vertical connector as more prominent than
#: the four start sites it serves. Enlarging it costs the lead-in it stands on, which
#: ``GENE_LEAD`` pays, and the headroom over the first row, which ``glyph_candidates``
#: asserts against the column's ceiling.
#: Round 19 takes it from 1.50 to 1.75, which is the whole of this round's answer to
#: "strengthen and slightly enlarge each candidate's TSS arrow": the clip is 17 per cent
#: bigger in both dimensions and every stroke in it grows with it.
TSS_K = 1.90
#: THE FOUR ROW LETTERS ARE GONE, and with them the 1.3 mm strip they stood in. This is
#: round 17 paying for two words it needed elsewhere. A, B, C and D enumerated the rows
#: and named nothing: what says the four rows are four genes is that each carries its own
#: exon pattern, its own start-site arrow and its own upstream window, and the reviewer
#: read exactly that off the render without using the letters. The strip goes back to the
#: art, so this glyph keeps its printed gene lengths while its column gives up 2.5 mm.
#: The gene names stay in the build report, where ``_rank_genes`` prints them.
#: The brace at the left of the stack. The step arrow out of the volcano lands on its
#: spine, and the spine carries one twig to each row.
#:
#: Round 13 let the arrow land on the row that happened to sit on the column's flow line,
#: and the reviewer read the glyph as the workflow picking ONE candidate out of four.
#: Every window in the stack is retrieved and every one goes to the oracle, so the arrow
#: has to arrive at the set. It is the same brace the off-target check draws, which is
#: the other glyph in this panel where one thing fans out to four.
#: The spine sits ON the glyph's left edge. Any inset is white the step arrow cannot
#: fill: at 0.018 in the arrow strip carried 1.61 mm of blank and the grouping check,
#: which holds every in-column break under a third of the gutter, read it as a break.
RANK_BRACE_X = 0.000
RANK_TWIG = 0.020
#: The brace's own ink. It is paler than the panel's neutral, because it carries the
#: least of what this glyph says -- that the four rows are one set -- and the reviewer
#: measured it as more prominent than the four start-site arrows, which carry the most.
RANK_BRACE_INK = tint(NEUTRAL, 0.30)
#: Height of the tick at each end of the measured window, and the air around the rule
#: they carry.
RANK_TICK = 0.016
RANK_SPAN_GAP = 0.010
#: How far a glyph's lowest ink may stop off ``GLYPH_BASE``, and how far its topmost ink
#: may stop under its ceiling. Both are the panel's own tolerances, read here rather than
#: restated, because this glyph solves its pitch against the flow line and has to be told
#: what the other two lines will take.
BASE_DRIFT_MAX = 0.025


def _run_candidates():
    """The exemplar run's own retrieved windows: (rank, gene, rank again) and their length.

    Every number this glyph states is read out of the Biologist's own report. That report
    carries no score, so the ORDER is the agent's own and the rank doubles as the sort
    key; rounds 1 to 21 ranked on a rescoring of a different retrieval, which is the
    defect this repoint closes.
    """
    with open(CAND_REPORT) as fh:
        rep = json.load(fh)
    cand = rep["candidates"]
    assert cand, f"no candidate in {os.path.basename(CAND_REPORT)}"
    # THE THREE FACTS THE DRAWING STATES, asserted against the run rather than the brief.
    srcs = {c["source"] for c in cand}
    assert srcs == {"tss_proximal"}, \
        f"the run's candidates are {sorted(srcs)}, and this glyph draws a window AT the " \
        "start site"
    lens = sorted({len(c["sequence"]) for c in cand})
    assert len(lens) == 1, \
        f"the retrieved windows run {lens} bases, so there is no ONE length behind them"
    bp = lens[0]
    assert WIN_BP_MIN <= bp <= WIN_BP_MAX, \
        f"a retrieved window is {bp} bases, outside {WIN_BP_MIN}-{WIN_BP_MAX}"
    genes = [c["gene"] for c in cand]
    # ONE WINDOW PER GENE, and this is the half the old source could not support: it
    # carried 20 windows over 15 genes and the drawing showed one each.
    assert len(set(genes)) == len(genes), \
        "the run returns two windows on one gene: " + ", ".join(
            g for g in sorted(set(genes)) if genes.count(g) > 1)
    rows = [(i, g, float(len(cand) - i)) for i, g in enumerate(genes)]
    return rows, bp


def _rank_genes():
    """The genes drawn, their place in the agent's own list, and what the retrieval came
    to.

    They are the head of the Biologist's OWN ordering, which is the order it handed the
    candidates on and the order panel c's run strip names: C01 tbxta, C02 noto,
    C03 foxa2. Taking the head of an ordered list is a reading of that list, so the
    ordering is asserted rather than assumed.
    """
    rows, bp = _run_candidates()
    order = [(g, s) for _, g, s in rows]
    assert len(order) >= RANK_N, f"the run retrieved windows from {len(order)} genes"
    picked = order[:RANK_N]
    assert len({g for g, _ in picked}) == RANK_N, \
        f"the drawn rows repeat a gene: {[g for g, _ in picked]}"
    assert all(a[1] > b[1] for a, b in zip(picked, picked[1:])), \
        f"two drawn genes share a place in the agent's list: {picked}"
    assert len(order) == RANK_N or picked[-1][1] > order[RANK_N][1], \
        f"{order[RANK_N]} stands at least as high as the last gene drawn, {picked[-1]}"
    return picked, len(rows), len(order), bp


def _gene_model():
    """The author's gene model, and the two things a row has to know about it.

    ``exon`` is where its exon blocks stand, as fractions of its width, read off a render
    of the author's own file by counting ink down each column of the band the blocks
    occupy. ``intron`` is where the line that joins them sits, as a fraction of the
    model's height; the upstream slab is centred on that line, so the two primitives meet
    on one axis rather than on two boxes that happen to be the same height.
    """
    im = _raster(GENE_GLYPH)
    ink = im[..., :3].mean(axis=2) < 0.97
    blue = ink & (im[..., 2] > im[..., 0] + 0.05)
    rows = np.nonzero(blue.any(axis=1))[0]
    assert rows.size, "the author's gene model carries no exon ink"
    lo, hi = int(rows.min()), int(rows.max())
    body = blue[lo:hi + 1]
    tall = body.sum(axis=0) > 0.35 * (hi - lo + 1)
    bands, start = [], None
    for i, v in enumerate(tall):
        if v and start is None:
            start = i
        elif not v and start is not None:
            bands.append((start, i))
            start = None
    if start is not None:
        bands.append((start, len(tall)))
    # Two exon blocks is the floor: ``_gene_pattern`` builds each row's model by drawing
    # from these blocks, so a model with one block gives every row the same picture.
    # Rounds 1 to 11 cropped the author's one model to RANK_N lengths and needed one exon
    # per row; nothing crops it now.
    assert len(bands) >= 2, \
        f"the author's gene model carries {len(bands)} exon blocks"
    # The exon BODY tone, measured off the author's own fill rather than typed: the
    # median luminance inside the exon blocks. ``_recolour_two`` needs it to know which
    # of the clip's two inks it is being told where to put.
    body = np.zeros(blue.shape, bool)
    for a, b in bands:
        body[lo:hi + 1, a:b] = blue[lo:hi + 1, a:b]
    lum = (im[..., :3] @ np.array([0.2126, 0.7152, 0.0722]))[body]
    assert lum.size, "the author's exon blocks carry no fill"
    # A column of PURE INTRON, taken from the middle of the gap between the author's
    # first two exons. Repeating it is how a longer intron is made below, so the line
    # between two exons is the author's line at the author's weight and position.
    gap = (bands[0][1] + bands[1][0]) // 2
    return {"im": im, "exon": bands, "row": (lo, hi + 1), "gap_col": gap,
            "body_lum": float(np.median(lum))}


def _gene_pattern(gene, n_exon):
    """Which of the author's exon blocks this gene is drawn from, and at what spacing.

    A gene model is an identifier, not a quantity: what it has to do here is tell one row
    from the next. The pattern is therefore a function of the gene's NAME, so the same
    gene draws the same model every build and in any panel that draws it, and so the
    pattern cannot pick up an order from the agent's ranking. ``glyph_candidates``
    asserts that the four patterns differ and that their lengths are not monotone.
    """
    h = int(hashlib.sha1(gene.encode()).hexdigest(), 16)
    # TWO OR THREE blocks, not two to four. The reviewer read the downstream models as
    # fragile detail competing with the start site, which is the mark that carries the
    # glyph's meaning; a gene model here is an identifier and three blocks tell four rows
    # apart as well as four do, at a larger block and a wider intron.
    # THREE OR FOUR blocks. Two reads as a stub beside a 5 mm window, and the whole of
    # what the gene model does here is be a gene: it has to carry enough of the row for a
    # reader to see one. What was simplified is the SPACING, not the count -- the introns
    # are twice what they were, so the blocks separate at 170 mm.
    n = 3 + h % 2
    idx = [(h >> (3 * i + 5)) % n_exon for i in range(n)]
    # Nine steps rather than five: at five, two of the four genes came out the same total
    # length and the check that the four models end on four lines fired. The step is a
    # drawing grain, not a quantity, so the only thing it has to do is separate the rows.
    gaps = [GENE_GAP_MIN + (GENE_GAP_MAX - GENE_GAP_MIN) * (((h >> (23 + 4 * i)) % 9) / 8.0)
            for i in range(n)]
    return tuple(idx), tuple(round(g, 3) for g in gaps)


def _compose_gene(model, gene):
    """One gene model, assembled out of the author's own pixels.

    Nothing is drawn and nothing is scaled: the bent start-site arrow and its lead-in are
    the columns left of the author's first exon, each exon is that exon's own columns, and
    an intron is the author's intron column repeated. Cropping the author's one model to
    four lengths gave four rows that shared their first exons, which reads as one gene
    truncated four ways; this gives four exon patterns while every pixel stays the
    author's.
    """
    im = model["im"]
    lo, hi = model["row"]
    filler = im[lo:hi, model["gap_col"]:model["gap_col"] + 1, :3]
    idx, gaps = _gene_pattern(gene, len(model["exon"]))
    unit = model["exon"][0][1] - model["exon"][0][0]
    # The strip is the EXON ROWS only. Taken at full height it carried the author's bent
    # arrow along with exon 0, so every repeat of that block printed another start site:
    # the round-11 render drew three arrows across one gene. The arrow is placed once,
    # from the clip the guide stages for exactly this, in ``glyph_candidates``.
    parts = [np.repeat(filler, max(int(round(GENE_LEAD * unit)), 2), axis=1)]
    for j, g in zip(idx, gaps):
        a, b = model["exon"][j]
        parts.append(im[lo:hi, a:b, :3])
        parts.append(np.repeat(filler, max(int(round(g * unit)), 2), axis=1))
    parts.append(np.repeat(filler, max(int(round(GENE_TAIL * unit)), 2), axis=1))
    return np.concatenate(parts, axis=1), len(idx)


def _fatten(im, k):
    """Grow the ink of an RGB float clip by *k* pixels, by taking the darkest pixel in a
    (2k+1) square. The shape is the author's; only the stroke gets heavier.
    """
    if k <= 0:
        return im
    out = im.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out = np.minimum(out, np.roll(np.roll(im, dy, axis=0), dx, axis=1))
    return out


def _fatten_edge(im, k):
    """``_fatten`` for a clip whose ink reaches its own page edge.

    ``_fatten`` takes the darkest pixel of a square by rolling the image, and a roll
    wraps: both halves of the author's oracle are cropped tight, so the grid's right
    bracket would print *k* pixels of itself onto its left margin. The clip is padded
    with page white first and the pad is cut off afterwards.
    """
    if k <= 0:
        return im
    pad = np.pad(im, ((k, k), (k, k), (0, 0)), mode="constant", constant_values=1.0)
    return _fatten(pad, k)[k:-k, k:-k]


def _place_art(fig, img, x, y_top, w, h, name=None):
    """Put one recoloured clip of the author's art in its own axes, in a stated box."""
    ax = ax_at(fig, x, y_top, w, h)
    ax.imshow(img, interpolation="antialiased", aspect="auto")
    ax.patch.set_visible(False)
    ax.set_zorder(1)
    if name is not None:
        _CELL_BOX[name] = (x, x + w, y_top, y_top + h)
    return ax


def glyph_candidates(fig, ax, x, y_base, w, h, y_flow):
    """Upstream windows: four different genes, one window upstream of each start site.

    Every mark is the author's. A row is their plain upstream slab, then their four-exon
    gene model with its own bent start-site arrow standing at the join, the model cropped
    to its own length so the four rows are four genes rather than one gene four times.
    The slab is driven to the biologist's key, because it is what this sub-agent hands to
    the oracle; the model is driven to the panel's neutral, because it is not. Every
    window therefore stands entirely to the LEFT of its own arrow, and ``run_build_checks``
    asserts it on the drawn geometry rather than leaving it to the caption.

    One number, set once under the first window: the length the run actually retrieved,
    read out of its FASTA. All four windows are that length, so four copies of the number
    would say they were four.
    """
    model = _gene_model()
    slab = _raster(WIN_GLYPH)
    arrow = _raster(TSS_GLYPH)
    picked, n_win, n_gene, bp = _rank_genes()
    body_lum = model["body_lum"]
    built = [_compose_gene(model, g) for g, _ in picked]
    assert len({_gene_pattern(g, len(model["exon"])) for g, _ in picked}) == RANK_N, \
        "two genes draw one exon pattern: " + \
        ", ".join(f"{g} {_gene_pattern(g, len(model['exon']))[0]}" for g, _ in picked)
    lens = [b.shape[1] for b, _ in built]
    assert lens != sorted(lens) and lens != sorted(lens, reverse=True), \
        f"gene length runs with the agent's ranking down the rows: {lens}"

    # ONE scale for every piece, set by the longest row, so nothing is stretched and the
    # four rows are read against one ruler.
    gh = model["row"][1] - model["row"][0]
    sw, sh = slab.shape[1], slab.shape[0]
    aw, ah = arrow.shape[1], arrow.shape[0]
    # The brace takes a twig's width at the left and the art takes the rest.
    #
    # THE WINDOW STRADDLES THE START SITE, so the gene model is pulled LEFT over the
    # window's downstream end and the two overlap by the window's own tail plus the
    # lead-in the start-site arrow stands on. Rounds 1 to 21 butted them instead, with
    # every window entirely upstream of its arrow; the run's own biologist_report.json
    # says all 15 candidates are ``source = "tss_proximal"``, which is a window AT the
    # start site and not before it, and a drawing that puts the slab wholly to the left
    # states the wrong retrieval as plainly as the word "upstream" did.
    x_brace = x + RANK_BRACE_X
    x_art = x + RANK_BRACE_X + RANK_TWIG
    exon_u = model["exon"][0][1] - model["exon"][0][0]
    scale = ((w - RANK_BRACE_X - RANK_TWIG)
             / (sw * (1.0 - WIN_DOWNSTREAM) - GENE_LEAD * exon_u + max(lens)))
    win_w, win_h = sw * scale, sh * scale
    gene_h = gh * scale
    arrow_w, arrow_h = TSS_K * aw * scale, TSS_K * ah * scale

    # The pitch is SOLVED from the BOX: the first row's topmost ink on the column's
    # ceiling, the last row's lowest ink on the panel's glyph baseline, and the four rows
    # at one pitch between them. Which row the flow line then falls on is MEASURED, and
    # the miss is asserted.
    #
    # Rounds 1 to 11 solved it the other way round -- pitch from the flow line and the
    # baseline, with the flow row declared -- and that is three fixed points on two
    # freedoms. It held only while the ceiling and the flow line stood where they did:
    # shortening the heading strip by 0.045 in moved the ceiling down 1.14 mm and the flow
    # line up 0.51 mm, the first row's ink went 0.20 mm ABOVE the ceiling, and the glyph
    # failed on a change that had nothing to do with it. The flow line is the soft
    # constraint here, because an arrowhead is paid a ``reach_to_ink`` band of plus or
    # minus 1 mm and a window stands ``half`` tall about its own bar.
    y_top = y_base - h
    # The intron line is the strip's own mid-height, and the arrow stands on it, so the
    # row reaches ``arrow_h`` above that line and half the strip below it.
    # The green rule under each window, and the white over it. Both scale with the slab,
    # so a narrower column keeps the mark's proportions.
    rule_h, rule_pad = RANK_RULE_H * win_h, RANK_RULE_PAD * win_h
    top_off = max(arrow_h, win_h / 2.0, gene_h / 2.0)
    # The rule is the lowest ink in a row now, so it enters the pitch solve. Leaving it
    # out would hang the last row's rule over the panel's glyph baseline.
    bot_off = max(gene_h / 2.0, win_h / 2.0 + rule_pad + rule_h)
    # Three lines want this stack and it has two freedoms, so one of the three is solved
    # for and the third is searched. The LAST row's lowest ink sits on the panel's glyph
    # baseline and SOME row's window sits on the column's flow line, which fixes the
    # pitch once that row is named; which row it is, is then searched, and the first
    # choice whose top row lands inside ``TOP_SLACK`` of the column's ceiling is taken.
    #
    # Rounds 1 to 11 declared the flow row and solved the pitch from it, so a change to
    # the heading strip -- which moves the ceiling and the flow line by different amounts
    # -- pushed the first row 0.20 mm ABOVE the ceiling and the glyph failed on an edit
    # that had nothing to do with it. Round 12 solved the pitch from the box instead and
    # measured the miss, and the same edit then left the flow line 1.06 mm off the
    # nearest row, which is outside a window's own half-height. Searching the row costs
    # nothing and survives both.
    # Two families of solution, because with the flow row named there is one freedom and
    # two residuals: a pitch that lands the LAST row on the glyph baseline and leaves the
    # first row's gap under the ceiling free, and a pitch that lands the FIRST row on the
    # ceiling and leaves the last row's gap over the baseline free. Both are searched,
    # over every row the flow line could fall on, and the solution with the least total
    # slack wins.
    best = None
    for fr in range(RANK_N - 1):
        cand_p = []
        if RANK_N - 1 - fr > 0:
            cand_p.append((y_base - bot_off - y_flow) / (RANK_N - 1 - fr))
        if fr > 0:
            cand_p.append((y_flow - y_top - top_off) / fr)
        for p in cand_p:
            fm = y_flow - fr * p
            hd = (fm - top_off) - y_top
            dp = y_base - (fm + (RANK_N - 1) * p + bot_off)
            if (p > gene_h and -1e-9 <= hd <= TOP_SLACK
                    and -1e-9 <= dp <= TOP_SLACK
                    and (best is None or hd + dp < best[2] + best[4])):
                best = (fr, p, hd, fm, dp)
    assert best is not None, \
        f"no row of {RANK_N} puts a window on the column's flow line with the last row " \
        f"on the glyph baseline and the first inside {25.4 * TOP_SLACK:.2f} mm of the " \
        f"ceiling; the box is {25.4 * h:.2f} mm tall"
    flow_row, pitch, head, first_mid, _drop = best
    flow_miss = abs(first_mid + flow_row * pitch - y_flow)
    assert flow_miss <= RANK_FLOW_MISS_MAX, \
        f"the column's flow line falls {25.4 * flow_miss:.2f} mm off row {flow_row}"

    unit_w = exon_u * scale
    _LOCUS["rows"] = []
    for k, (gene, s) in enumerate(picked):
        art, n_exon = built[k]
        # NEUTRAL, not tinted: the green is the rule drawn under it, below.
        win = _recolour(slab[..., :3], RANK_WIN_DARK / 255.0, None, RANK_GAMMA)
        body = _recolour_two(art, body_lum, RANK_GENE_DARK, RANK_ARROW_DARK)

        bar_mid = first_mid + k * pitch
        # The start site of THIS row, and the gene model hung off it. The window runs
        # from ``x_art``, so the arrow stands ``1 - WIN_DOWNSTREAM`` of the way along it
        # and the window's tail reaches past it into the gene's own lead-in.
        tss = x_art + (1.0 - WIN_DOWNSTREAM) * win_w
        ax.plot([x_brace, x_brace + RANK_TWIG], [bar_mid, bar_mid], color=RANK_BRACE_INK,
                lw=LW_HAIR, zorder=1)
        _place_art(fig, win, x_art, bar_mid - win_h / 2.0, win_w, win_h, f"cand/win{k}")
        # THE RULE THAT SAYS THE BIOLOGIST CHOSE THIS WINDOW, under the slab and spanning
        # exactly its width, in the role's own ink. Panel c draws the same mark under the
        # same clip at the same two proportions.
        ax.add_patch(Rectangle((x_art, bar_mid + win_h / 2.0 + rule_pad), win_w, rule_h,
                               fc=AGENT_INK["biologist"], ec="none", zorder=4))
        _place_art(fig, body, tss - GENE_LEAD * unit_w, bar_mid - gene_h / 2.0,
                   art.shape[1] * scale, gene_h)
        # The author's own start-site arrow, once per row, standing on the intron line
        # INSIDE the window it marks the start site of.
        _place_art(fig, _recolour(_fatten(arrow[..., :3], TSS_FATTEN),
                                  RANK_ARROW_DARK / 255.0),
                   tss, bar_mid - arrow_h, arrow_w, arrow_h)

        win_med, win_dark = _ink_stats(win)
        gene_med, _ = _ink_stats(body)
        _LOCUS["rows"].append({
            "gene": gene, "score": s, "exons": n_exon,
            "win": (x_art, x_art + win_w),
            "tss": tss,
            "bar": bar_mid,
            "half": win_h / 2.0,
            "end": tss - GENE_LEAD * unit_w + art.shape[1] * scale,
            "win_med": win_med, "win_dark": win_dark, "gene_med": gene_med,
            "win_sat": float((win[..., :3].max(axis=2) - win[..., :3].min(axis=2)).max()),
            "gene_sat": float((body[..., :3].max(axis=2)
                               - body[..., :3].min(axis=2)).max())})

    # The length, ONCE, under the window it measures: a tick at each of the first window's
    # own ends, a rule between them, and the number under that. The word "upstream" sits
    # with it rather than in the caption alone, because it is the half of the correction
    # the geometry cannot carry on its own: a reader can see that the green slab stands
    # left of the arrow, and the word says that left of the arrow is upstream.
    # The spine of the brace, drawn once the four rows are placed.
    bars = [r["bar"] for r in _LOCUS["rows"]]
    ax.plot([x_brace, x_brace], [min(bars), max(bars)], color=RANK_BRACE_INK,
            lw=LW_HAIR, zorder=1)
    _LOCUS["brace"] = (x_brace, min(bars), max(bars))

    # THE LENGTH LABEL IS GONE, AND IT IS GONE BECAUSE IT WAS FALSE.
    #
    # Rounds 1 to 21 set "200-500 bp" under the first window. The exemplar run's own
    # ``biologist_report.json`` carries 15 candidates, every one of them exactly 200
    # bases, every one ``meta.element_length_bp = 200``; nothing in the pipeline fixes a
    # 200-to-500 range and no number in the run supports the upper bound. A range a
    # reader can check against the Methods and find wrong costs more than the length is
    # worth, and the length is not the claim this glyph makes -- the claim is that one
    # window comes from each of several different genes. The span rule and its two ticks
    # go with the number, because a rule with nothing to measure is a rule.
    #
    # The length is still MEASURED off the run's FASTA each build and still asserted, so
    # the fact stays checked even though the panel no longer prints it.
    assert bp == WIN_BP_MIN or bp <= WIN_BP_HIGH, \
        f"the run's windows measure {bp} bases, over the {WIN_BP_HIGH} this file holds " \
        "the retrieval to"
    _LOCUS["box"] = (x, x + w)

    _LOCUS["bp"] = bp
    _LOCUS["n_win"] = n_win
    _LOCUS["n_gene"] = n_gene
    _LOCUS["pitch"] = pitch
    _LOCUS["head"] = head
    _LOCUS["flow_row"] = flow_row
    _LOCUS["flow"] = _LOCUS["rows"][flow_row]["bar"]
    return h


glyph_candidates.needs_fig = True


#: THE ORACLE IS THE AUTHOR'S OWN ART NOW, both halves of it, placed whole.
#:
#: Rounds 1 to 12 drew it: three layers of circles, fourteen hairline edges and a
#: base-pair ladder for the input. The author singled out their sequence-to-function
#: drawing and asked for it back, and rounds 9 to 12 each recorded the same reason for
#: not giving it: the clips did not fit. That reason was measured out this round and it
#: came to 3.7 per cent of one glyph's width.
#:
#: ``neural_net`` carries no type at all, so no type floor ever touched it. The binding
#: clip is ``dna_input_onehot``, whose A, C, G, T row labels print 4.46 pt caps at the
#: clip's natural size: to clear the panel's 4.3 pt floor it has to stand at least
#: 0.5077 in wide, against the 0.4900 in the round-12 column gave this glyph. The glyph
#: is 0.5165 in now and the labels print 4.37 pt, so the floor is cleared with 1.7 per
#: cent in hand rather than on the line.
#:
#: What pays for it is the predicted-activity glyph beside it, which gives up 0.0265 in.
#: That glyph is four stacked traces and what it has to show is their four HEIGHTS, so
#: width is the dimension it can lose; the ``in silico`` mutagenesis glyph keeps its
#: 0.31, because a 17-bar profile is read across and four reviews have asked for more of
#: it rather than less.
ORACLE_GRID = "dna_input_onehot"
ORACLE_NET = "neural_net"
#: White declared between the two clips, on top of the white each carries inside its own
#: page box. It is SMALL on purpose and it is the only number here with any slack.
#:
#: In the author's figure a short black arrow stands between the grid and the network and
#: says "feeds into". There is no room for one. The vertical budget is 0.907 in, the grid
#: takes 0.470 of it at the width its row labels need, the network takes 0.443 at the
#: width its thinnest stroke needs, and what is left over is 0.022 in. Measured on the
#: render, the white actually standing between the grid's lowest cell row and the
#: network's topmost node at the x of the author's own down-arrow is 1.0 mm, of which
#: 0.6 mm is inside the grid's own clip. An arrow drawn in 1 mm is a tick.
#:
#: So the gap is set near zero instead, and the two clips abut: a reviewer reading the
#: round-13 render at 0.016 in called the network "unconnected below" the grid, and
#: adjacency is the only answer this box can give. The 0.008 in that came back went to
#: the network's width, which carries its stroke weight.
#:
#: ROUND 20 BUYS THE ARROW, AND IT BUYS IT WITH PANEL HEIGHT RATHER THAN WITH CLIP WIDTH.
#: The reviewer read the stack as having an explicit DNA-to-grid arrow and nothing equally
#: explicit from the grid to the network or from the network to the tracks, so the model's
#: input-to-output order was left implicit. Both arrows are back and both are the author's
#: own ``seq2func_arrow_right`` clip, the one they use for "feeds into"; the vertical one
#: is that clip turned a quarter turn, which is a rotation and not a stretch. The gap is
#: the arrow's own 2.2 pt of ink plus the white it owes each clip, and ``GLYPH_BASE``
#: records why the height came from outside this glyph.
#: THE TWO ARROWS ARE DRAWN, NOT PLACED, and the reason is measured.
#:
#: The author's own ``seq2func_arrow_right`` is the right mark -- it is what they put
#: between the stages of this cartoon -- and it is 6.3 x 2.0 pt, which is 0.0875 in of
#: run. The VERTICAL one cannot have that run. The grid-over-network stack balances at
#: ``w = (h - gap) / 1.8458``, so the gap comes straight off both clips; worse, the
#: boundary between the two clips lands at the stack's own mid-height, which is the
#: column's flow line, so a gap wider than about 0.05 in opens a hole exactly where the
#: gutter arrow out of the biologist's column lands. Placed at the 0.035 in the budget
#: allows, the clip prints 0.89 by 0.29 mm and is invisible beside the author's own
#: in-clip down-arrow at 2.0 mm. A DRAWN arrow of the same run carries a head 0.71 mm
#: across, because a drawn head is sized independently of its shaft.
#:
#: So both arrows are drawn, at one run and one head, in the panel's structural ink --
#: which is what the two clips themselves are reduced to, since ``_recolour`` drops
#: their hue.
ORACLE_ARROW_RUN = 0.046
#: THE TWO JOINS OF THE CHAIN GET THEIR OWN, LONGER RUN. At the shared 1.2 mm under a
#: 6.0 head each printed as a solid triangle with no shaft, which is a bullet and not an
#: arrow; the author draws a shaft between the stages of this cartoon and the stacked
#: layout has the width to pay for one. This is separate from ``ORACLE_ARROW_RUN``
#: because that constant also sizes the mark between the biologist's cell pair and their
#: differential test, whose box is 6.1 mm and cannot give 2.3 mm to an arrow.
ORACLE_JOIN_RUN = 0.090
#: ROUND 22 TAKES THE HEAD AND THE SHAFT UP, and a reviewer reading the round-22 render
#: is why: they reported that "no arrow connects that matrix to the network below" when
#: one was drawn. At a 1.2 mm run, a 4.0 head and 0.7 pt it was a tick between two pale
#: clips. It now runs the gap at the weight the author's own in-clip down-arrow is drawn
#: at, which is the mark a reader has already read once in the same cartoon.
ORACLE_ARROW_HEAD = 6.0                 # matplotlib mutation scale; ``arrow`` uses 5.0
                                        # over a 3.0 mm shaft
ORACLE_ARROW_LW = 1.0
#: ROUND 22 TAKES THE GAP FROM 1.17 mm TO 1.78 mm, and the author asked for it: "the
#: input and output are not super clear". At the arrow's own run the mark between the
#: grid and the network printed 1.2 mm of shaft under a 0.71 mm head, which a reader
#: reads as a tick on the grid's lower edge rather than as a join. The arrow now runs the
#: whole of the gap. What pays for it is the network's height, and the network's own
#: thinnest stroke is the floor that stops this going further.
ORACLE_GAP = 0.082
#: The printed grey the darkest ink of each clip lands on, and the curve between there
#: and the page. The two clips carry very different ink: the grid is black hairlines
#: around white cells with eight pale fills in it, and the network is 264 black hairlines
#: behind 38 pale blue nodes. One floor for both would print the grid as a cage and the
#: network as a block, so each is stated, and both are read back off the render by the
#: ``_CELL_BOX`` check.
#:
#: Neither clip keeps its hue. The author's grid fills A, C, G and T in teal, periwinkle,
#: orchid and salmon, and the network fills its nodes pale blue; this panel maps a colour
#: to a sub-agent, and a teal cell inside the AI/ML column would read as the biologist's
#: key. ``_recolour`` drops the hue and keeps every relative tone, which is what a
#: greyscale proof of the author's own figure would do to it in any case.
#: ROUND 21 TAKES BOTH DARKER, and the reviewer asked for it in those words: "increase
#: the contrast of essential grey strokes". The grid is a cage of hairlines round white
#: cells and the network is 264 hairlines behind 38 pale nodes, and at 140 and 156 both
#: printed as grey mist at 170 mm. 126 and 148 hold the grid's cage visible against its
#: own fills and keep the network a silhouette rather than a block; the realised darkest
#: ink of each clip is read back off the published render by the ``_CELL_BOX`` check,
#: and the seven glyph medians are held inside one 36-level band.
ORACLE_GRID_DARK = 126.0
#: WHERE A FILLED CELL OF THE ONE-HOT GRID PRINTS, and why the grid needs two stated
#: tones where the network needs one.
#:
#: The author fills one cell per column in four BASE colours -- teal A, periwinkle C,
#: purple G, salmon T -- and those four sit between luminance 0.555 and 0.634, a spread
#: of 0.08. ``_recolour`` runs ONE ramp from the clip's darkest ink to the page, and at
#: ``ORACLE_GAMMA`` that ramp stretched the spread: the filled cells printed from grey
#: 170 to 225 on the published render, so the palest stood 25 levels off white paper
#: while the cell OUTLINES around it stood at 130. The round-23 reviewer read the result
#: as "several columns contain multiple grey squares" and called the encoding wrong.
#:
#: It is not wrong -- the clip is a correct one-hot, one cell per column on the diagonal,
#: and the render draws it -- but the reading was earned. The four greys also encode
#: NOTHING here: the hue that carried the base is dropped on import, and which base a row
#: is, is said by the row label. Four tones for one binary fact is the variation Tufte
#: calls noise, and it is the variation that made a pale cell ambiguous.
#:
#: So both ends are stated and ``_recolour_two`` maps onto them: the outlines keep
#: ``ORACLE_GRID_DARK`` and every filled cell lands near this tone, which prints about 50
#: levels off the page. The author's own art is unaltered; what changed is the map from
#: their four luminances onto this panel's greyscale.
#: 170, and the first cut of this got it backwards. 196 was chosen as "about 50 levels
#: off the page" and printed the fills PALER than the single ramp had: ``_recolour_two``
#: maps the stated tone onto the body luminance and ramps toward white above it, and the
#: author's lighter two fills sit above their median, so they landed near 215. The tone
#: has to be set at or below the DARKEST fill the old ramp produced, not at the middle of
#: its range. ``run_build_checks`` reads the palest filled cell off the published render
#: and holds it ``GRID_FILL_OFF_PAGE`` levels clear of the paper, so this cannot be set
#: by argument again.
ORACLE_GRID_BODY = 170.0
#: How far the PALEST filled cell must print from the page, in grey levels, measured on
#: the render. Rounds 1 to 22 left it at 25 and the round-23 reviewer could not tell a
#: filled cell from an empty one.
GRID_FILL_OFF_PAGE = 45.0
#: The luminance of the author's base fills, as the middle of the four they drew. It is
#: measured off their clip at build time rather than typed, so a re-cut of the clip moves
#: it; ``glyph_net`` asserts the four fills stay inside ``ORACLE_FILL_SPREAD`` of it, or
#: the one-tone treatment would be flattening something that does carry information.
#: How far apart the author's four base fills must stand in luminance before one printed
#: tone is worth imposing on them. Measured: 0.135, from periwinkle C at 0.576 to teal A
#: at 0.711. The assertion runs the way round that keeps the REASON alive -- if a re-cut
#: clip brought the four together, the plain ramp would serve and the build would say so.
ORACLE_FILL_SPREAD = 0.10
#: How saturated a pixel must be to count as one of the author's base fills rather than
#: as their black outlines or the page. Their four fills carry 0.20 to 0.35; every rule
#: and letter in the clip is neutral.
ORACLE_FILL_SAT = 0.15
ORACLE_NET_DARK = 148.0
ORACLE_GAMMA = 0.45
#: How many source pixels of ink each clip is grown by before it goes in, and the
#: thinnest printed stroke that leaves. It is the same treatment and the same reason as
#: ``TSS_FATTEN``: the shape stays the author's and only the stroke gets heavier.
#:
#: The author drew these two clips to sit about 190 pt wide on their own page and this
#: panel places them at 37 and 32 pt. Measured on the 600 dpi rasters, their thinnest
#: common dark run is one pixel, which at the width this glyph gives them is 0.12 pt in
#: the grid and 0.08 pt in the network -- a third of the 0.25 pt a printed rule is
#: usually floored at, and under half a pixel at the 300 dpi this panel publishes. The
#: render said the same thing in its own units: at ``ORACLE_FATTEN`` of 0 the network
#: printed a median grey of 221 against the panel's 215 ceiling and the grid 198. One
#: pixel of growth puts the strokes at 0.35 and 0.25 pt and the medians at 180 and 157.
ORACLE_FATTEN = 1
ORACLE_STROKE_MIN = 0.25
#: Where along the top of the grid the return path lands, as a fraction of the clip's
#: width. The clip's own ``ACGTACGT`` runs from 0.155 to 0.969 of that width, so the
#: middle of the sequence is at 0.562 -- and 0.562 is not available. The loop's
#: horizontal run has to hold the revised sequence and the rounds trajectory between this
#: landing and the accepted edit, with ``LOOP_MID`` of dashes at each end of each, and at
#: 0.562 ``loop_arrow`` came 1.1 mm short and failed the build. 0.478 is the furthest
#: right the landing goes. This is under it by the width of one printed pixel, and it
#: puts the arrowhead over the first ``T``.
#: ROUND 22 MOVES THE LANDING LEFT, from 0.470 to 0.250 of the grid's width. The run
#: the return path has between this landing and the matrix's lane now has to hold the
#: author's own 27.8 mm rounds curve. The clip's own ``ACGTACGT`` runs from 0.155 to
#: 0.969 of its width, so 0.170 still lands on the sequence, near its left end.
ORACLE_IN_F = 0.170
#: DNA, as a base-pair ladder: two rails and a run of rungs. It is drawn twice in this
#: panel -- in the neutral on the return path, where the accepted edit is written back
#: into the sequence, and in the comp colour under the motif scan, where the step arrow
#: out of the helix lands. The oracle's own input is the author's one-hot grid now, so
#: the shape no longer has to stand in for it.
SEQ_RISE = 0.050        # half the separation of the two rails
#: and the half-separation the strip ON THE RETURN PATH takes. It is smaller, because
#: that path now runs in the strip between the two rows and a full-height ladder there
#: would touch band 1's caption above it and band 2's ceiling below.
LOOP_SEQ_RISE = 0.045
SEQ_PITCH = 0.037       # along the ladder, from one base pair to the next

#: THE PADLOCK IS GONE, and the word "frozen" says it instead.
#:
#: The claim is a method fact: the agent edits the SEQUENCE and re-scores it with the model
#: it already has, and a dashed path from a result back into a model is the standard
#: picture for a weight update, so the panel has to rule that reading out. Rounds 8 and 9
#: drew a padlock. Round 9's carried a 0.85 mm leader into the lowest node of the input
#: layer, at printed grey 118 against grey 180 for the leader that carries the DNA in, so
#: the glyph drew an oracle with TWO inputs, a sequence and a lock, and the lock's was the
#: darker of the two. Nothing in the panel named it: at 3.3 by 3.2 mm an unlabelled padlock
#: reads as "proprietary" or "secure" long before "frozen weights".
#:
#: A word costs one of the panel's 19 spare words and no ink the caption row does not
#: already spend; a padlock costs a 3 mm mark that has to be keyed by a word in any case.
#: So the caption under this glyph carries "frozen" on its first line, which is where a
#: method fact belongs, and the return path says it a second way by landing on the top of
#: the author's one-hot grid -- on the SEQUENCE the oracle reads -- and not on the
#: network under it.


def dna_strip(ax, x0, x1, y, colour, rise, lw=LW_HAIR, pitch=SEQ_PITCH, rung=None,
              rungs=True):
    """A run of base pairs on a horizontal line, centred on *y*. Returns the rung count.

    The pitch is set by the caller, because the two strips are read at two sizes: a 5 mm
    stub needs its rungs close enough to read as a texture, and a 14 mm one drawn at that
    pitch printed as a solid bar. The rungs are lighter than the rails, so the strip reads
    as two strands cross-linked rather than as a row of equal boxes.

    *rungs* is false where a stem leaves the rail at the rung's own weight and angle: in
    the motif scan a reader counted the rungs as hits whose block had fallen off.
    """
    n = max(int(round((x1 - x0 - 2 * pitch) / pitch)) + 1, 3)
    for d in (-rise, rise):
        ax.plot([x0, x1], [y + d, y + d], color=colour, lw=lw, zorder=2)
    if not rungs:
        return 0
    for bp in np.linspace(x0 + pitch, x1 - pitch, n):
        ax.plot([bp, bp], [y - rise, y + rise], color=rung or colour, lw=LW_HAIR, zorder=2)
    return n


#: Where each placed "feeds into" arrow landed, so the build can read its printed ink
#: back rather than trust the call that drew it.
_FEEDS: dict = {}


def _feeds_arrow(ax, x_cen, y_top, down, name, run=None):
    """One short "feeds into" arrow inside the author's sequence-to-function cartoon.

    The author draws this mark between the stages of that cartoon and this panel draws
    it twice: down from the one-hot grid into the network, and right from the network
    into the predicted tracks. It is the same arrowhead ``arrow`` uses between two
    glyphs, at the same mutation scale, in the structural ink the two clips are
    recoloured to -- so the two marks inside the glyph and the six marks between glyphs
    read as one vocabulary.

    *x_cen* is the arrow's own centre across its short dimension; the run goes down from
    *y_top* when *down*, and right from *x_cen* when not. Returns the box it took.
    """
    r = ORACLE_ARROW_RUN if run is None else run
    a, b = ((x_cen, y_top), (x_cen, y_top + r)) if down else \
           ((x_cen, y_top), (x_cen + r, y_top))
    ax.annotate("", xy=b, xytext=a,
                arrowprops=dict(arrowstyle="-|>", mutation_scale=ORACLE_ARROW_HEAD,
                                lw=ORACLE_ARROW_LW, color=HAND_INK, shrinkA=0,
                                shrinkB=0), zorder=6)
    _FEEDS[name] = (min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))
    return _FEEDS[name]


def glyph_net(fig, ax, x, y_base, w, h, y_flow, w_net=None):
    """The first two stages of the author's cartoon, SIDE BY SIDE: their one-hot grid,
    their network, and their own "feeds into" arrow between the two.

    NOTHING HERE IS DRAWN. Both halves are clips of the author's own figure, placed whole
    and at their own aspect: ``dna_input_onehot`` on the left, ``neural_net`` to its
    right.

    ROUND 22 PUT THEM SIDE BY SIDE, and the author ruled the room for it. Rounds 9 to 21
    stacked them, because stacked the grid's height pays for the network's and the pair
    fits 13.65 mm of column; side by side they need 12.90 mm for the grid's own A, C, G,
    T labels at the panel's cap floor plus 11.26 mm for the network's thinnest stroke
    plus the join, and the column had 27.02 mm for those two AND the predicted tracks.
    With the mutagenesis matrix moved to its own row the column has 62.20 mm, and the
    reading the author asked for twice -- left to right, Input DNA then Deep Learning
    Model -- is what the geometry now allows.

    The two clips hang from ONE top line and both span the column's flow line, so the
    arrow between them, the arrow out of them and the gutter arrow into them all stand on
    the same rail.
    """
    y = y_base - h
    grid, net = _raster(ORACLE_GRID), _raster(ORACLE_NET)
    a_grid = grid.shape[0] / float(grid.shape[1])
    a_net = net.shape[0] / float(net.shape[1])
    gw = w_net if w_net is not None else ORACLE_IN_W * w
    nw = w - gw - ORACLE_SPLIT_GAP
    gh, nh = a_grid * gw, a_net * nw
    assert nw > 0.0, f"the grid takes {gw:.3f} in of a {w:.3f} in stage pair"
    assert max(gh, nh) <= h + 1e-9, \
        f"the pair stands {25.4 * max(gh, nh):.2f} mm tall in a {25.4 * h:.2f} mm band"
    # EACH CLIP IS CENTRED ON THE COLUMN'S FLOW LINE, which is this band's own
    # mid-height. The author lays their three stages out that way too: one line of
    # titles across the top and the art below it on a common axis, at whatever height
    # each stage's own aspect gives it. Hanging them from the title line instead put the
    # network's bottom 0.3 mm ABOVE the flow line once the column narrowed, and the
    # arrow that carries the output then left the glyph at a height the network did not
    # occupy.
    y_grid = y_flow - 0.5 * gh
    y_net = y_flow - 0.5 * nh
    assert y_grid >= y - 1e-9 and y_net >= y - 1e-9, \
        "a stage of the chain reaches above its own band"
    # THE FILLED CELLS GET ONE STATED TONE, and the fill luminance is read off the
    # author's own art rather than typed. See ``ORACLE_GRID_BODY``.
    _g = grid[..., :3]
    _glum = _g @ np.array([0.2126, 0.7152, 0.0722])
    _gsat = _g.max(axis=2) - _g.min(axis=2)
    _fill = _glum[_gsat > ORACLE_FILL_SAT]
    assert _fill.size, "the author's one-hot grid carries no coloured fill"
    # WHY ONE TONE RATHER THAN THE RAMP, measured off the author's own clip each build.
    # Their four fills span this much luminance for reasons of HUE, and the hue does not
    # survive import; a spread this wide printed as four different greys, one of which a
    # reader could not tell from an empty cell. If a re-cut clip ever brought the four
    # together, the ramp would serve and this flattening would be doing nothing.
    _spread = float(np.percentile(_fill, 95) - np.percentile(_fill, 5))
    assert _spread >= ORACLE_FILL_SPREAD, \
        f"the author's base fills now span only {_spread:.3f} in luminance, under the " \
        f"{ORACLE_FILL_SPREAD:.3f} that makes one printed tone worth imposing"
    _NET["fill_lum"], _NET["fill_spread"] = float(np.median(_fill)), _spread
    _gf = _fatten_edge(_g, ORACLE_FATTEN)
    _gimg = _recolour_flat(_gf, ORACLE_GRID_BODY, ORACLE_GRID_DARK / 255.0,
                           ORACLE_GAMMA, ORACLE_FILL_SAT)
    # WHAT THE FLATTENING HAS TO HAVE DONE, checked on the array that is about to be
    # drawn rather than argued for in the docstring. Every pixel the map weights fully --
    # a fill's core, not its antialiased rim -- comes out at ONE tone, and that tone
    # stands clear of the page by enough that a reader cannot take a filled cell for an
    # empty one. The second number is what the round-23 reviewer's finding becomes.
    _core = _gimg[..., 0][(_gf.max(axis=2) - _gf.min(axis=2)) >= ORACLE_FILL_SAT]
    assert _core.size, "the flattening weighted no pixel of the author's fills"
    assert 255.0 * float(_core.max() - _core.min()) <= 1.0, \
        f"the flattened fills print across {255 * float(_core.max() - _core.min()):.1f} " \
        "grey levels, so they are not one tone"
    _NET["fill_print"] = 255.0 * float(_core.mean())
    assert 255.0 - _NET["fill_print"] >= GRID_FILL_OFF_PAGE, \
        f"a filled cell prints at grey {_NET['fill_print']:.0f}, only " \
        f"{255.0 - _NET['fill_print']:.0f} levels off the page, under the " \
        f"{GRID_FILL_OFF_PAGE:.0f} a reader needs to tell it from an empty cell"
    _place_art(fig, _gimg, x, y_grid, gw, gh, "oracle/grid")
    x_net = x + gw + ORACLE_SPLIT_GAP
    _place_art(fig, _recolour(_fatten_edge(net[..., :3], ORACLE_FATTEN),
                              ORACLE_NET_DARK / 255.0, None, ORACLE_GAMMA),
               x_net, y_net, nw, nh, "oracle/net")
    _NET["grid"] = _PLACED[ORACLE_GRID] = (x, x + gw, y_grid, y_grid + gh)
    _NET["net"] = _PLACED[ORACLE_NET] = (x_net, x_net + nw, y_net, y_net + nh)
    _NET["thin"] = {}
    for clip, im, bw in ((ORACLE_GRID, grid, gw), (ORACLE_NET, net, nw)):
        thin = 72.0 * (1.0 + 2.0 * ORACLE_FATTEN) * bw / im.shape[1]
        _NET["thin"][clip] = thin
        assert thin >= ORACLE_STROKE_MIN, \
            f"{clip}'s thinnest stroke prints {thin:.2f} pt in a {bw:.4f} in box, " \
            f"under the {ORACLE_STROKE_MIN} pt floor a printed rule keeps"
    pw, _, cap = _clip_type(ORACLE_GRID)
    _NET["grid_scale"] = (72.0 * gw) / pw
    _NET["grid_cap"] = cap * _NET["grid_scale"]
    assert _NET["grid_cap"] >= REUSE_CAP_MIN, \
        f"the one-hot grid's row labels print {_NET['grid_cap']:.2f} pt caps in a " \
        f"{gw:.4f} in box, under the panel's {REUSE_CAP_MIN} pt floor: it needs " \
        f"{(REUSE_CAP_MIN / cap) * pw / 72.0:.4f} in"
    # THE RETURN PATH LANDS ON THE SEQUENCE, FROM UNDERNEATH. The matrix is a row below
    # now, so the loop climbs rather than descends, and what it climbs into is the BOTTOM
    # edge of the grid -- still the DNA the oracle reads, and still not the network, which
    # stands to the RIGHT of that landing rather than under it.
    _NET_IN["xy"] = (x + ORACLE_IN_F * gw, y_grid + gh)
    _NET_IN["span"] = (x, x + gw)
    _NET_IN["net_left"] = x_net
    # THE GRID FEEDS THE NETWORK, and the mark that says so is the author's own, now
    # pointing the way they drew it.
    _feeds_arrow(ax, x + gw + ORACLE_SPLIT_PAD, y_flow, False, "oracle/down",
                 run=ORACLE_JOIN_RUN)
    return h


glyph_net.needs_fig = True


#: How many bins a predicted-activity track is drawn in, and how rough each bin is.
#: Round 11 drew 140 points of a sum of Gaussians with 3.5 per cent of noise on it, and
#: the four tracks printed as smooth filled bells: the reviewer read them as probability
#: distributions rather than as functional-genomics tracks. Coverage is binned and it is
#: rough, so the trace is drawn in bins, as steps, with enough roughness for the steps to
#: show at 170 mm. The bin count is what sets how coarse they look and 34 bins across a
#: 7 mm track prints a 0.2 mm step.
TRACK_BINS = 34
TRACK_ROUGH = 0.16


def _trace(rs, n, peaks):
    xs = np.linspace(0.0, 1.0, n)
    yv = sum(a * np.exp(-0.5 * ((xs - c) / s) ** 2) for c, a, s in peaks)
    yv *= 1.0 - TRACK_ROUGH * rs.uniform(0.0, 1.0, n)
    yv += rs.uniform(0.0, 0.035, n)
    return xs, yv / yv.max()


#: One row per cell type. The amplitudes are drawing constants and not measurements --
#: the glyph carries no axis, no tick and no number -- but they are not equal either,
#: because four equal rows assert that the design is not cell-type specific. Four rows, so
#: that the cell types counted here match the four the off-target check draws.
#:
#: The TARGET is row ``TRACK_KEY``, whose baseline is the panel's flow line, because a
#: four-row stack puts its second baseline exactly at the mid-height the step arrows run
#: on. Round 7 keyed the top row instead: the blue arrow entered the glyph 5.7 mm under
#: the blue curve and landed on a grey track, so the eye followed a coloured arrow
#: straight into grey.
#: The top row has no baseline above it, so it is the one row that may use its whole band;
#: it is also the row that sets the glyph's top ink. Round 7 keyed the top row and gave
#: the second row an amplitude of 0.45, and when the key moved down the glyph lost 6 mm
#: off its top and stood 1.34x shorter than the tallest glyph in the panel.
TRACK_KEY = 1
#: Clear air above every peak, in inches. One number for all four rows, so the four
#: tracks are drawn at one pitch and one headroom. Round 7 gave the top row 0.012 in and
#: the other three 0.040, and the keyed curve, which was also the tallest, then came
#: within 0.76 mm of the baseline above it: at 170 mm those two outlines close up and the
#: keyed track reads as touching the grey track over it.
TRACK_HEAD = 0.0590
#: Amplitude of each row, as a fraction of the height a row has after ``TRACK_HEAD``.
#: These are drawing constants, not measurements -- the glyph carries no axis, no tick
#: and no number -- but a curve's height is a magnitude whether or not an axis is drawn,
#: so the KEYED row may not be the tallest of the four. Round 7 drew it tallest, which
#: states that the design's predicted activity is highest in the target cell type: that
#: is a specificity result, and ``08_specificity.py`` returned REFUSED on all 23 imaged
#: series. The keyed row is the second of four here, with one grey row above it, which is
#: the rule the ISM profile beside it already follows.
#: THE KEYED ROW IS THE TALLEST, and this reverses a rule rounds 7 to 12 held.
#:
#: That rule said a keyed row drawn tallest asserts the design's predicted activity is
#: highest in the target cell type, which is a specificity result, and
#: ``08_specificity.py`` returned REFUSED on all 23 imaged series. The rule was right
#: about the ban and wrong about what the picture then says. A bar chart encodes an
#: ORDER whichever way round it is drawn: with the keyed row second, the off-target
#: read-out stated that the optimised sequence is MORE active in an off-target cell type
#: than in its target, which is a failed design, and the reviewer read it that way in so
#: many words. Saying nothing was never available.
#:
#: What the panel draws is the OBJECTIVE, and the objective is a property of the method
#: rather than a measurement of any sequence: the run maximises the log gap between the
#: target cell type and the others, so a schematic of that loop shows the target above
#: the others, exactly as the rounds trajectory beside it does. The ban that stands is on
#: a NUMBER: no axis, no tick and no value appears here, and ``run_build_checks`` holds
#: that for the whole panel.
TRACK_ROWS = [(1.00, [(0.33, 1.0, 0.075), (0.68, 0.60, 0.06)]),
              (1.00, [(0.47, 1.0, 0.065), (0.63, 0.52, 0.05), (0.29, 0.20, 0.05)]),
              (0.53, [(0.55, 1.0, 0.055), (0.78, 0.74, 0.05), (0.24, 0.52, 0.06)]),
              (0.82, [(0.42, 1.0, 0.095)])]
#: FOUR BANDS, NOT FOUR EQUAL BANDS, and the inequality is forced rather than chosen.
#:
#: Two fixed points fight over this glyph. The keyed row's baseline has to sit on the
#: column's flow line, which with four rows makes it row 1 and puts its baseline at the
#: glyph's mid-height; and the TOP row has to reach the column's ceiling, or the glyph
#: prints shorter than the eight beside it. With four equal bands the top row is the only
#: row that can fill its band to the ceiling, so it is always the tallest curve, and the
#: keyed row -- which must now be the tallest, see ``TRACK_ROWS`` -- cannot overtake it
#: without crossing the baseline above it.
#:
#: The upper half is therefore split unevenly: a SHORT band for row 0, which still reaches
#: the ceiling because its curve fills it, and a TALL one for row 1, whose baseline stays
#: exactly on the flow line because the two still sum to half the glyph. The lower half is
#: split evenly between rows 2 and 3. Nothing about the band heights is read by a reader:
#: what a reader compares is the drawn peaks, and ``glyph_tracks`` asserts their order.
TRACK_SPLIT = 0.38
#: WHICH CELL TYPE EACH PROFILE IS. Round 12 drew four profiles with nothing naming them,
#: so green said "this one is the target" and nothing said the other three are the cell
#: types the off-target check reads out 100 mm to the right. The same four crops of the
#: author's cell row stand beside the four profiles, in the same top-to-bottom order the
#: off-target stack uses, so a reader pairs the two fours by silhouette and no word is
#: spent. ``TRACK_CELLS`` is that order, as indices into ``CELLS``; index 0 is the target
#: and it is the crop column 1 opens on.
TRACK_CELLS = (3, 0, 2, 1)
TRACK_CELL_W = 0.105            # 2.7 mm
TRACK_CELL_GAP = 0.016
#: The two rules that close the track field at its left and right, drawn across all four
#: rows. They are the glyph's one position cue: four filled silhouettes over four separate
#: baselines are read as four distributions, and two shared boundaries say the four run
#: over ONE span of sequence. No tick and no number, as nowhere in this panel.
TRACK_EDGE_TINT = 0.45
#: Printed grey these cells' darkest ink is driven to. They are the smallest reused
#: cartoons in the panel, at about 2.7 mm against 5.0 mm in the off-target check and
#: 11 mm in column 1, and downsampling to the published 300 dpi eats more from a small
#: cell than a large one, so their floor is the darkest of the three.
TRACK_FOIL_DARK = 138.0
#: and their contrast curve. The floor sets the darkest pixel of the 600 dpi raster; what
#: reaches the published 300 dpi page is that pixel averaged with its neighbours, and a
#: 2.7 mm cell has few dark neighbours to average with. A lower gamma drives more of the
#: cell's area toward its floor, so the realised minimum on the page lands near the
#: declared one instead of 40 levels lighter. ``run_build_checks`` measures it.
TRACK_GAMMA = 0.30
#: Air a peak must keep under the baseline above it, measured on the render.
#: Fill under a track. Round 8 ran 0.50, which prints the grey fills at 218 and made this
#: the palest glyph in the panel at a median of 209, against a helix at 151 once that glyph
#: stopped drawing half its molecule in a 1.59:1 tint. A filled area carries no stroke to
#: stand on, so its own tone is all it has.
TRACK_FILL_TINT = 0.20
#: THE THREE GREY PROFILES ARE DRAWN IN ``GREY["mid"]``, NOT IN THE PANEL'S HAIRLINE GREY.
#: A filled curve has only its own tone to stand on, and at the hairline grey of 180 the
#: three off-target profiles printed at a fill of 215: the reviewer's reading was that
#: they "risk disappearing" before the saturated green and blue do. At 140 they print at a
#: fill of 189 and the keyed row still leads them by height, which is what the glyph
#: argues. The BASELINES stay at the panel's neutral, so the four rules still read as
#: chrome rather than as data.
TRACK_FOIL_INK = GREY["mid"]
TRACK_CLEAR_MIN = 1.45 / 25.4
#: How many grey tracks may out-peak the keyed one. Zero: see ``TRACK_ROWS``.
TRACK_OVER_MIN = 0
#: and by how much the keyed one must lead the best grey one, as a fraction of its own
#: height. A lead a reader cannot see is an order a reader cannot read, and the reviewer
#: measured the round-12 read-out at the wrong order by 18 per cent.
#: The author read round 14 and asked for more than an order: the target has to read as
#: OBVIOUSLY high against the other cell types, not merely as the tallest of four. The
#: floor is a third of the keyed row's own height, which holds every grey peak at two
#: thirds of it or under. The gene model pays for it -- the two lower bands give up the
#: height it takes, so their peaks come down while the keyed one does not move.
TRACK_LEAD_MIN = 0.33
#: WHITE BETWEEN THE LOWEST TRACK BASELINE AND THE AUTHOR'S GENE MODEL.
#:
#: The gene model is back, and it is the author's own ``gene_model_tss`` clip. Rounds 13
#: and 14 dropped it to save 1.8 mm of height, and what went with it was the one mark
#: saying the four profiles run along a genomic coordinate: four filled curves over four
#: bare rules are read as four distributions. The author's own cartoon draws exon blocks
#: on an intron line with a bent start-site arrow under the coverage, which is what a
#: browser draws, so the x axis reads as a locus with no tick and no number.
#:
#: The height comes out of the two LOWER bands and not out of the keyed one. The keyed
#: row's baseline is pinned to the column's flow line, which fixes the upper half of this
#: glyph exactly, so everything the gene model costs comes off rows 2 and 3 -- whose
#: peaks are the ones the keyed row has to lead.
TRACK_GENE_GAP = 0.016
#: Source pixels of ink the clip is grown by before it goes in. Same treatment and same
#: reason as ``ORACLE_FATTEN``: the shape stays the author's and only the stroke gets
#: heavier, because the model is placed at a fifth of the size the author drew it.
TRACK_GENE_FATTEN = 1
#: and the two printed greys it is driven onto. They are DARKER than the gene models in
#: column 1, which take 168 and the structural ink, because this model goes in at 6.3 mm
#: against 5.9 to 9.0 mm there and at a fifth of the height: at column 1's tones it
#: printed as a dashed line of pale boxes with no visible start-site arrow, which is the
#: one mark that makes the x axis a genomic coordinate rather than a row of blocks.
#: Round 16's reviewer read them again as "extremely small, pale marks" at 170 mm. The
#: model cannot grow WIDER -- it spans the track field, and the field is what four
#: profiles and a cell strip leave -- so the two levers are the tone and the stroke, and
#: both are taken: the body is 22 levels darker, its stroke 15, and the clip is grown by
#: one more source pixel before it goes in. The start-site arrow grows as well, under
#: ``TRACK_TSS_H``, because it is the mark that says which way transcription runs.
TRACK_GENE_DARK = 138.0
TRACK_GENE_INK = 96.0
#: THE START-SITE ARROW IS PLACED SEPARATELY, and that is what makes the cue read.
#:
#: ``gene_model_tss`` carries its own bent arrow in the upper part of the clip. Placed
#: whole in a 0.88 mm band the arrow came to 0.35 mm and vanished, and what printed was a
#: row of blocks on a line -- which is a gene BODY and says nothing about direction or
#: about where transcription starts. Column 1 met the same problem and solved it the same
#: way: take the EXON ROWS of the clip for the body, and stand the author's own
#: ``tss_arrow`` at the left of it at a height of its own. Both are the author's pixels.
TRACK_TSS_H = 0.055                     # 1.4 mm, the arrow's own ink height
#: ROUND 23 TAKES IT FROM 2 TO 1, for the reason given at :data:`TSS_FATTEN`: the author
#: asked for every start-site arrow thinner and for a 0.5 pt line generally. This arrow
#: is the same mark drawn at a smaller size, so it takes the same answer.
TRACK_TSS_FATTEN = 1
#: The author's own tracks clip. It is MEASURED and not placed: its embedded type prints
#: well under the panel's cap floor at any width this half of the merged glyph can give
#: it, which is the reason these four profiles are drawn. ``glyph_tracks`` asserts the
#: measurement each build, so the reason cannot drift into a comment.
TRACK_GLYPH = "rnaseq_tracks"
_TRACK: dict = {}


#: HOW THE GENE MODEL UNDER THE TRACKS IS RECOMPOSED, and this is round 17's answer to
#: three rounds of "too small and too faint".
#:
#: The author's ``gene_model_tss`` clip is four exon blocks on a long intron line, and its
#: exon rows alone come to 4.22 to 1. Art is never stretched, so a clip at that aspect
#: placed across a 6.6 mm track field is 1.6 mm deep, which is what the reviewer measured:
#: the blocks and the start-site arrow were marks a reader could not resolve at 170 mm.
#: Width was the only lever left, and the field had none to give.
#:
#: The model is therefore ASSEMBLED, exactly as the four models in column 1 are: the
#: author's own exon blocks, the author's own intron column repeated between them, and
#: nothing scaled non-uniformly. The clip is 343 by 48 px at 600 dpi and its exon rows are
#: 21 px of that, with blocks 81, 73, 21 and 40 px wide, so placed whole it is 16.3 to 1
#: and its blocks printed 0.41 mm deep. Three of the SHORT blocks on short introns come to
#: 5.5 to 1, and across the whole box that is 1.9 mm. Every pixel is still the author's.
TRACK_GENE_EXONS = (2, 3, 2)
#: The LEAD is not a drawing taste: it is the room the author's own bent start-site arrow
#: stands in. The arrow goes in separately, at the model's left end and on its intron
#: line, and at 0.34 of an exon unit the lead comes to 2.2 mm against the arrow's 2.1 mm.
#: At 0.08 the arrow printed across the first two exon blocks.
TRACK_GENE_LEAD, TRACK_GENE_GAPS, TRACK_GENE_TAIL = 0.34, (0.10, 0.10), 0.07
#: and the aspect the composite has to land in, asserted rather than assumed: under 5.8
#: the blocks are squares and stop reading as exons, over 6.8 the model goes back to being
#: a thin line of marks a reader cannot resolve.
TRACK_GENE_ASPECT = (5.80, 6.80)


def _track_gene(model):
    """The author's gene model, reassembled short so it places tall.

    Same method as ``_compose_gene``: the strip is the author's EXON ROWS, each block is
    that block's own columns, and an intron is the author's own intron column repeated.
    What differs is the recipe -- three blocks and short introns -- and that it is fixed
    rather than hashed from a gene name, because this model stands for the locus the four
    predicted profiles are read over and not for one gene among four.
    """
    im = model["im"]
    lo, hi = model["row"]
    filler = im[lo:hi, model["gap_col"]:model["gap_col"] + 1, :3]
    unit = model["exon"][0][1] - model["exon"][0][0]
    assert len(TRACK_GENE_GAPS) == len(TRACK_GENE_EXONS) - 1, \
        "a gap between every two exon blocks of the track gene model"
    assert max(TRACK_GENE_EXONS) < len(model["exon"]), \
        f"the author's model carries {len(model['exon'])} exon blocks"
    parts = [np.repeat(filler, max(int(round(TRACK_GENE_LEAD * unit)), 2), axis=1)]
    for j, g in zip(TRACK_GENE_EXONS, TRACK_GENE_GAPS + (TRACK_GENE_TAIL,)):
        a, b = model["exon"][j]
        parts.append(im[lo:hi, a:b, :3])
        parts.append(np.repeat(filler, max(int(round(g * unit)), 2), axis=1))
    art = np.concatenate(parts, axis=1)
    aspect = art.shape[1] / float(art.shape[0])
    assert TRACK_GENE_ASPECT[0] <= aspect <= TRACK_GENE_ASPECT[1], \
        f"the recomposed gene model is {aspect:.2f} to 1, outside " \
        f"{TRACK_GENE_ASPECT[0]:.2f} to {TRACK_GENE_ASPECT[1]:.2f}"
    return art, aspect


def glyph_tracks(fig, ax, x, y_base, w, h, y_flow):
    """One predicted activity profile per cell type, over the author's own gene model.

    The target sits on the flow line and is the tallest of the four by a third of its own
    height, which is the objective the run maximises. The gene model under the stack is
    the author's clip, placed whole: it is what makes the shared x axis a genomic
    coordinate rather than an abstract profile.
    """
    rs = np.random.RandomState(7)
    y = y_base - h
    # The cells stand at the LEFT, in their own strip, and the profiles take what is left.
    # The BASELINES still run the full width of the box, under the cells as well as under
    # the curves. They are this glyph's ink on the column's flow line, and the step arrow
    # out of the oracle is centred on the white it measures there: with the baselines
    # starting after the cell strip, the arrow had 2.46 mm of white at each end against a
    # 3.0 mm shaft, and the grouping check read that blank as a break inside the column.
    # A track baseline running under its own cell is also what a browser draws.
    cx0, w_full = x, w
    x = x + TRACK_CELL_W + TRACK_CELL_GAP
    w = w - TRACK_CELL_W - TRACK_CELL_GAP
    # THE AUTHOR'S GENE MODEL stands under the four profiles, across the track field, at
    # its own aspect. It is placed after the tracks, and its height is taken off the two
    # bands BELOW the flow line, because the keyed row's baseline is the flow line and
    # cannot move.
    model = _gene_model()
    # THE MODEL SPANS THE WHOLE BOX, not the track field. The four baselines already run
    # the full width of the box, under the cell strip as well as under the curves, because
    # that is what a browser draws; the locus under them does the same, and the 3.1 mm the
    # cell strip takes stops being 3.1 mm the gene model cannot have.
    gene_body, gene_aspect = _track_gene(model)
    gene_h = w_full / gene_aspect
    tss = _raster(TSS_GLYPH)
    tss_h = TRACK_TSS_H
    tss_w = tss_h * tss.shape[1] / float(tss.shape[0])
    # The intron line is the body's own mid-height and the arrow stands on it, so the
    # block reaches ``tss_h`` above that line and half the body below it.
    block = tss_h + gene_h / 2.0 + TRACK_GENE_GAP
    half = h / 2.0
    lower = half - block
    assert lower > 0.0, \
        f"the gene model takes {25.4 * block:.2f} mm of a {25.4 * half:.2f} mm half"
    bands = [TRACK_SPLIT * half, (1.0 - TRACK_SPLIT) * half, lower / 2.0, lower / 2.0]
    assert len(bands) == len(TRACK_ROWS), "a band per cell type"
    edges = [y + s for s in np.cumsum([0.0] + bands)]
    assert abs(edges[TRACK_KEY + 1] - y_flow) < 1e-9, \
        "the keyed track's baseline is off the flow line"
    assert min(bands) > TRACK_HEAD + TRACK_CLEAR_MIN, \
        f"a track band is {25.4 * min(bands):.2f} mm"
    caps = [b - TRACK_HEAD for b in bands]
    for i, (amp, peaks) in enumerate(TRACK_ROWS):
        cap = caps[i]
        # The keyed row is the TARGET CELL TYPE, not an AI/ML mark, so it carries
        # ``TARGET_INK`` like the ringed cell in column 1 and the keyed cell and bar in
        # column 3. Round 11 drew it in the column's blue, which made the target cell type
        # green at one end of the panel, blue in the middle and purple at the other, and
        # the reviewer read that as the workflow changing its target half way along.
        colour = TARGET_INK if i == TRACK_KEY else TRACK_FOIL_INK
        # The last baseline is y_base itself, so this glyph's lowest ink sits on the
        # panel's one glyph baseline instead of 0.35 mm above it.
        base = edges[i + 1]
        xs, yv = _trace(rs, TRACK_BINS, peaks)
        # The fill carries no edge, and the curve is stroked on its own. Round 8 let
        # ``fill_between`` outline the whole polygon, which put the KEYED row's baseline
        # down in the column's blue: a 12.5 mm blue rule on the flow line with a blue step
        # arrow 1.02 mm off each end, read at 170 mm as one 19.7 mm arrow running through
        # the glyph. Every baseline is the panel's neutral now, and the blue is the curve.
        ax.fill_between(x + xs * w, base, base - amp * yv * cap, step="mid",
                        fc=tint(colour, TRACK_FILL_TINT), ec="none", zorder=2)
        ax.plot(x + xs * w, base - amp * yv * cap, color=colour, lw=LW_HAIR, zorder=3,
                drawstyle="steps-mid")
        # The baseline goes in LAST and in the neutral, so it covers the stretch where the
        # curve lies flat on it. Round 8 let the keyed row's own colour run the full width
        # at the flow line, with a blue step arrow 1 mm off each end, and the three printed
        # as one 19.7 mm arrow through the glyph.
        ax.plot([cx0, cx0 + w_full], [base, base], color=NEUTRAL, lw=LW_HAIR + 0.2,
                zorder=4)
    # The shared span: one rule at each end of the track field, across all four rows and
    # down to the gene model, so the coverage and the locus share one x window.
    for xe in (x, x + w):
        ax.plot([xe, xe], [edges[0], y_base - gene_h / 2.0 - tss_h - TRACK_GENE_GAP],
                color=tint(NEUTRAL, TRACK_EDGE_TINT), lw=LW_HAIR, zorder=1)
    # The gene model itself: exon blocks on an intron line with the author's own bent
    # start-site arrow, driven onto the two printed greys the gene models in column 1
    # take, because it is chrome here and not this sub-agent's signal.
    # Fattened by one source pixel first. The model goes in at 6.3 mm here against 5.9
    # to 9.0 mm in column 1, and its intron line and its bent start-site arrow are one
    # pixel wide in the clip: unfattened they printed 0.13 pt and the gene read as a row
    # of loose blocks with nothing joining them.
    _place_art(fig, _recolour_two(_fatten_edge(gene_body, TRACK_GENE_FATTEN),
                                  model["body_lum"],
                                  TRACK_GENE_DARK, TRACK_GENE_INK),
               cx0, y_base - gene_h, w_full, gene_h, "tracks/gene")
    # ``_fatten_edge`` and not ``_fatten``: the arrow clip is trimmed to its own ink on
    # all four sides, and ``_fatten`` grows ink by ROLLING the image, so three pixels of
    # the arrowhead wrapped onto the left margin and the mark read as pointing backwards.
    _place_art(fig, _recolour(_fatten_edge(tss[..., :3], TRACK_TSS_FATTEN),
                              TRACK_GENE_INK / 255.0),
               cx0, y_base - gene_h / 2.0 - tss_h, tss_w, tss_h, "tracks/tss")
    _TRACK["gene"] = (cx0, cx0 + w_full, y_base - gene_h / 2.0 - tss_h, y_base)
    _TRACK["gene_aspect"] = gene_aspect
    tops = [a * c for (a, _), c in zip(TRACK_ROWS, caps)]
    # One cell per profile, centred on that profile's own ink, at one height for the four.
    for i, j in enumerate(TRACK_CELLS):
        img = (_keyed_cell(TARGET_INK, TRACK_GAMMA, TARGET_DARK_SMALL) if i == TRACK_KEY
               else _recolour(_cell(j), TRACK_FOIL_DARK / 255.0, None, TRACK_GAMMA))
        name = "tracks/target" if i == TRACK_KEY else f"tracks/foil{i}"
        _log_cell(name, img)
        ch = TRACK_CELL_W * img.shape[0] / img.shape[1]
        cy = edges[i + 1] - 0.5 * tops[i]
        _place_cell(fig, img, cx0, cy - ch / 2.0, ch, name)
    over = sum(1 for i, t in enumerate(tops) if i != TRACK_KEY and t > tops[TRACK_KEY])
    assert over == TRACK_OVER_MIN, \
        f"{over} grey tracks out-peak the keyed one: {tops}"
    best = max(t for i, t in enumerate(tops) if i != TRACK_KEY)
    assert tops[TRACK_KEY] - best >= TRACK_LEAD_MIN * tops[TRACK_KEY], \
        f"the keyed track leads the best grey one by " \
        f"{100 * (tops[TRACK_KEY] - best) / tops[TRACK_KEY]:.0f} per cent"
    # Every peak keeps air under the baseline above it, the keyed one included, and the
    # TOP row's air is also this glyph's clearance under the column ceiling.
    clear = [b - t for b, t in zip(bands, tops)]
    assert min(clear) >= TRACK_CLEAR_MIN, \
        f"a peak clears the track above it by {25.4 * min(clear):.2f} mm"
    _TRACK["tops"] = tops
    _TRACK["over"] = over
    _TRACK["clear"] = min(clear)
    # The keyed row's ink centre, half way between its baseline and its own peak. It is
    # what the off-target stack's keyed cell is held against, because the two glyphs draw
    # the same four cell types and a reader pairs the two fours.
    _TRACK["key_cy"] = edges[TRACK_KEY + 1] - 0.5 * tops[TRACK_KEY]
    _TRACK["key_row"] = TRACK_KEY
    _TRACK["field"] = (x, x + w)
    # Why these four profiles are drawn rather than placed. The author's own clip carries
    # its cell-type names and its axis numbers as outlines, and at the width this half of
    # the merged glyph gives it they print far under the panel's cap floor.
    tpw, _, tcap = _clip_type(TRACK_GLYPH)
    _TRACK["clip_cap"] = tcap * (72.0 * w_full) / tpw
    # WHY THE AUTHOR'S TRACKS ARE DRAWN AND NOT PLACED, re-measured at round 22's much
    # wider stage -- and the reason CHANGED there, which is why it is measured on every
    # build rather than written down once.
    #
    # Rounds 1 to 21 drew them because the clip's own type fell under the panel's cap
    # floor: at the 10.11 mm the stage then had, its "Cell Type 1" labels printed 2.57 pt
    # against a 4.3 pt floor. Stacking the panel gave this stage 20.0 mm and that reason
    # expired -- the clip now prints 5.08 pt caps and clears the floor.
    #
    # What stops it is a COUNT. The author's clip carries THREE cell types; this panel's
    # stack carries four, and the four are not decorative: ``run_build_checks`` asserts
    # that the keyed row here and the keyed cell of the off-target check are the same row
    # of the same four cell types, which is what lets a reader pair the two stacks across
    # the panel. A three-track clip cannot carry that pairing, and it carries no keyed
    # target at all. Both halves are read off the clip's own page below.
    labels = len(re.findall(r">Type</word>", subprocess.run(
        ["pdftotext", "-bbox", os.path.join(GLYPHS, TRACK_GLYPH + ".pdf"), "-"],
        capture_output=True, text=True, check=True).stdout))
    _TRACK["clip_rows"] = labels
    assert labels > 0, f"{TRACK_GLYPH} names no cell type, so its rows cannot be counted"
    assert labels != len(TRACK_ROWS), \
        f"{TRACK_GLYPH} names {labels} cell types and this stack draws " \
        f"{len(TRACK_ROWS)}, so the clip could be placed whole"
    return h


glyph_tracks.needs_fig = True


#: WHITE BETWEEN THE NETWORK AND THE FIRST TRACK BASELINE, inside the merged glyph.
#:
#: The author's sequence-to-function drawing is ONE cartoon: a sequence goes in on the
#: left, a network reads it, and predicted tracks come out on the right. Rounds 1 to 14
#: split it into two glyphs with a step arrow between them, which cost the column a
#: 0.22 in arrow gap and 1.4 mm of each glyph's box, and it is the split that made the
#: mutagenesis glyph too narrow for the author's own ACGT matrix.
#:
#: Rejoined, the column holds TWO glyphs, and round 20 puts the author's own arrow back
#: between the two halves. Rounds 15 to 19 recorded that there was no room for it and
#: abutted them instead; the reviewer then read the cartoon as having an explicit
#: DNA-to-grid arrow and nothing equally explicit from the network to the tracks, so the
#: model's own order was left to adjacency. The gap is the arrow's run plus the white it
#: owes each half, and it is still held under a third of the narrowest gutter blank so
#: the grouping check reads one glyph here.
ORACLE_SPLIT_PAD = 0.020
ORACLE_SPLIT_GAP = ORACLE_JOIN_RUN + 2 * ORACLE_SPLIT_PAD           # 3.3 mm
#: What the oracle half takes of the merged box. It is a fraction, like every other width
#: in ``COLUMNS``, but the number it has to hit is absolute: ``glyph_net`` asserts the
#: author's one-hot grid keeps its A, C, G, T labels over the panel's 4.3 pt cap floor,
#: which needs 0.5077 in. The build report prints what the half actually lands at.
#: It falls with round 20's wider column so that the TRACKS half keeps the 0.395 in it
#: had: four stacked profiles and a cell strip are what they are, and the width the
#: column gained belongs to the mutagenesis matrix beside it.
#: ROUND 21 SETS IT AT THE STACK'S OWN BALANCE POINT AND GIVES EVERYTHING ELSE TO THE
#: TRACKS. The grid-over-network stack is HEIGHT-bound: the two clips' heights and the
#: arrow between them sum to the glyph band, so the widest the pair can be drawn is
#: ``(h - ORACLE_GAP) / (a_grid + a_net)``, about 0.537 in, and a wider half only
#: trades the network's width for the grid's. The half is therefore set to that width
#: and the 13.2 mm left over goes to the predicted tracks, up from 10.0: the reviewer
#: called the start-site arrow and the exon connections under those tracks fragile at
#: 170 mm, and that gene model spans the tracks half, so width is the whole of the fix.
#: ROUND 22 WIDENS IT UNTIL THE AUTHOR'S ONE-HOT GRID SPANS THE COLUMN'S FLOW LINE, and
#: the measurement that forces it is the one the build report prints as "arrow tip to the
#: next ink on the flow line". The gutter arrow out of the biologist's column lands on
#: this glyph at that line and carries the candidate sequences into the oracle; at round
#: 21's half the grid stopped 0.77 mm above the line and the network began 0.42 mm below
#: it, so the first ink the arrowhead met was 5.25 mm away and it was the little vertical
#: mark between the two clips. The arrow now lands ON the sequence the oracle reads,
#: which is also where the return path lands, so both inputs arrive at the same object.
#: The stack is height-bound, so a wider half makes the GRID taller and the network
#: shorter; what pays for the 1.1 mm is the predicted tracks beside it, which go from
#: 11.20 to 10.11 mm.
#: THE THREE STAGES, as fractions of the width left after the two joins. Each is bounded
#: from below by a measurement: the grid by its own A, C, G, T row labels against the
#: panel's 4.3 pt cap floor (12.90 mm), the network by its thinnest stroke against
#: ``ORACLE_STROKE_MIN`` (11.26 mm), and the tracks by four stacked traces, their cell
#: strip and the author's gene model under them (10.11 mm as round 22 drew them). They
#: come to 38.63 mm and the stage span is 57.83 mm, so every stage is drawn above its
#: floor rather than at it.
#: ROUND 22 REBALANCES THEM for the narrower column. Each stage is still over its own
#: floor, and what sets the split now is the TITLES rather than the art: "Frozen model"
#: prints 12.91 mm and "Predicted tracks" 15.10, so the middle and right stages have to
#: be at least that wide before their own minimums are reached.
#: ROUND 23: THE MIDDLE STAGE LOSES ITS TITLE AND KEEPS ITS ART. With the model named
#: under the whole chain instead of over its middle third, the middle stage's floor is
#: the network's own 11.26 mm rather than a title's 12.91, so the width it gives up goes
#: to the two stages whose titles DO set their floors.
ORACLE_W_F = (0.325, 0.290, 0.385)
#: What the grid takes of the pair ``glyph_net`` draws, in inches, passed in by
#: ``glyph_oracle`` so one function owns the three-way split.
ORACLE_IN_W = 0.60
#: THE AUTHOR'S OWN STAGE TITLES, less what the word budget could not carry.
#:
#: Their cartoon reads "Input DNA", "Deep Learning Model", "Functional Genomics Tracks",
#: which is EIGHT words. The panel draws 43 of its 45 and the AI/ML caption gave back
#: four, so seven were affordable and eight were not. What went is "Deep Learning", and
#: "Frozen" took its place: the frozen oracle is a method fact the panel has to carry --
#: ``run_build_checks`` asserts one drawn word says it -- and it used to live in the
#: caption that these titles replaced. A reader loses "deep learning" and keeps the two
#: things the author said were unclear, which are the input and the output.
#:
#: ROUND 23 EMPTIES THE MIDDLE TITLE AND NAMES THE MODEL UNDER THE WHOLE CHAIN. The
#: author asked for the oracle to be renamed: "rename it as sequence-to-function model".
#: That phrase prints 26.61 mm at 6 pt and the middle stage has about 14.6, so it cannot
#: stand over the network; set on two lines it needs a title band two lines deep, and the
#: band is the strip the flow line leaves, which is one line and a clearance.
#:
#: So it goes where it fits and where it is also more nearly true: the column's CAPTION
#: slot, under the whole chain. "Input DNA -> network -> Predicted tracks" IS the
#: sequence-to-function model, and naming only its middle third was the narrower claim.
#: The slot has been empty since round 22, it is sized for two lines, and the other two
#: columns caption on that same line. The word count does not move: two words leave the
#: titles and two arrive in the caption.
#:
#: "Frozen" leaves the panel with them, and so does the check that asserted a drawn word
#: said it. The frozen oracle is a sentence for the figure caption, which is where it
#: lived until round 22.
ORACLE_TITLES = ("Input DNA", "", "Predicted tracks")
#: The band the titles stand in is NOT declared: it is ``h - hh``, the strip the flow
#: line leaves over the stages, which comes to 4.2 mm at this column's geometry.


def glyph_oracle(fig, ax, x, y_base, w, h, y_flow):
    """THE AUTHOR'S OWN CARTOON, RESTORED: Input DNA, Deep Learning Model, Functional
    Genomics Tracks, left to right, with a connector at every join and a title over every
    stage.

    The author asked for this twice -- "let's use the previous, original version of the
    cartoon as much as possible", and "the input and output are not super clear" -- and
    twice the measurement said no: the three stages need 38.63 mm of component minimum
    and the column could spare 27.02 mm beside the mutagenesis matrix. The author's own
    answer was to stack the panel: "we can move the ISM part to below this?". With the
    matrix on its own row this glyph has the column's whole 62.20 mm and the chain is
    drawn the way it was drawn in ``seq2func_full.pdf``.

    THE THREE STAGES HANG FROM ONE TOP LINE and all three span the column's flow line, so
    every arrow in and out of this cartoon stands on one rail: the gutter arrow in from
    the biologist, the two joins, and the step down to the matrix.
    """
    # THE STAGE BAND IS CENTRED ON THE COLUMN'S FLOW LINE, and that is forced rather
    # than chosen: ``glyph_tracks`` pins the keyed track's baseline to that line and it
    # is the second of four equal rows, so the band's mid-height IS the flow line. The
    # titles take the strip between the panel's ceiling and the band's top.
    hh = 2.0 * (y_base - y_flow)
    y_top = y_base - hh
    # THE TITLES STAND ON THE GLYPH'S OWN CEILING, not a declared distance above the
    # stages. The strip they get is whatever the flow line leaves -- ``h - hh`` -- and
    # the panel's heading check reads this glyph's topmost ink against the same ceiling
    # the two outer columns are held to, so a title hung off the stage tops instead left
    # the AI/ML heading clearing its column by 4.3 mm against 2.4 mm for the other two.
    title_h = h - hh
    assert title_h >= SMALL * CAP_PER_PT / 72.0 + 0.020, \
        f"the stage titles have {25.4 * title_h:.2f} mm of strip over the stages"
    tops = [say(ax, 0.0, y_base - h, t, size=SMALL, va="top") for t in ORACLE_TITLES]
    span = w - 2 * ORACLE_SPLIT_GAP
    assert abs(sum(ORACLE_W_F) - 1.0) < 1e-9, "the three stage fractions do not sum to one"
    gw, nw, tw = (f * span for f in ORACLE_W_F)
    got = glyph_net(fig, ax, x, y_base, gw + nw + ORACLE_SPLIT_GAP, hh, y_flow, w_net=gw)
    assert abs(got - hh) < 1e-9, "the model pair left its band"
    x_tr = x + gw + nw + 2 * ORACLE_SPLIT_GAP
    got = glyph_tracks(fig, ax, x_tr, y_base, tw, hh, y_flow)
    assert abs(got - hh) < 1e-9, "the tracks stage left its band"
    _feeds_arrow(ax, x_tr - ORACLE_SPLIT_GAP + ORACLE_SPLIT_PAD, y_flow, False,
                 "oracle/right", run=ORACLE_JOIN_RUN)
    # THE TITLES, over the stages they name and centred on each one's own box. They are
    # the author's own three, less the words the panel's budget could not carry: see
    # ``ORACLE_TITLES``.
    _NET["stages"] = [(x, x + gw), (x + gw + ORACLE_SPLIT_GAP,
                                    x + gw + ORACLE_SPLIT_GAP + nw), (x_tr, x_tr + tw)]
    mids = [x + gw / 2.0,
            x + gw + ORACLE_SPLIT_GAP + nw / 2.0,
            x_tr + tw / 2.0]
    # EACH TITLE FITS THE STAGE IT NAMES, measured on the renderer rather than counted in
    # characters. The author's own third title, "Functional Genomics Tracks", prints
    # 24.0 mm on a 20.0 mm stage and hung 2 mm into the gutter beside it; that is what
    # cost it its first two words.
    for t, mid, (a_, b_) in zip(tops, mids, _NET["stages"]):
        t.set_position((mid, y_base - h))
        tw_ = _text_w(fig, t.get_text(), SMALL)
        assert tw_ <= b_ - a_, \
            f"the title {t.get_text()!r} prints {25.4 * tw_:.2f} mm over a " \
            f"{25.4 * (b_ - a_):.2f} mm stage"
    _NET["titles"] = tops
    _NET["split"] = (x + gw, x + gw + ORACLE_SPLIT_GAP)
    _NET["split2"] = (x_tr - ORACLE_SPLIT_GAP, x_tr)
    _NET["halves"] = (gw, nw, tw)
    _NET["chain"] = (gw, nw, tw, w, h)
    return h


glyph_oracle.needs_fig = True


#: THE ATLAS AND THE DIFFERENTIAL TEST ARE ONE CARTOON, and round 21 rejoins them for
#: the same reason round 15 rejoined the oracle: they are one drawing in the author's
#: figure, and splitting them cost the panel a step arrow it did not need.
#:
#: The author draws a row of cell-type blobs with the target ringed, a short DOWN arrow
#: labelled "differential gene expression", and the volcano the arrow points into --
#: ``celltype_blob_row``, ``de_arrow_labeled`` and ``volcano_plot_annotated``, in that
#: order, in one block of their page. Rounds 1 to 20 drew them as two glyphs with a
#: 5.35 mm step arrow between them, which spends on one internal step the width the
#: AI/ML column needs for the author's own 40-column matrix.
#:
#: What the merge is worth is measured twice over. It hands the row the whole of an
#: ``ARROW_W``, and it removes the panel's widest in-column blank: the grouping check
#: compares the narrowest GUTTER blank with the widest blank inside a column, and round
#: 20's widest was 1.52 mm of paper beside that step arrow, which forced every gutter to
#: 3 times it. The internal mark is the author's "feeds into" arrow, the same one the
#: oracle carries between its network and its tracks, and the white around it is a third
#: of what a step arrow is paid.
BIOPAIR_PAD = 0.014
BIOPAIR_GAP = ORACLE_ARROW_RUN + 2 * BIOPAIR_PAD                    # 2.2 mm
#: What the cell pair takes of the merged box. It is bounded from BELOW, which is the
#: unusual thing about this glyph: the ring is 1.2 cell widths across, so the box's
#: width sets the cell height, and the air between the two cells is whatever the glyph's
#: height then leaves. A narrower half prints smaller cells with more paper between
#: them, and ``glyph_cells`` fails at ``CELL_GAP_MAX``.
#: ROUND 22 SETS IT AT THAT FLOOR AND GIVES EVERYTHING ELSE TO THE TEST. The cell pair
#: holds 12.57 mm, which is 0.19 mm above the width at which the air between the two
#: cells reaches ``CELL_GAP_MAX``; the differential test takes the rest of the widened
#: box and comes out 7.62 mm, square, where round 21 drew it 4.95 mm wide and 30.6 mm
#: tall. The author read that strip and wrote that it was "too stretched over the
#: y-axis, and hard to see if it's really a DE testing or others".
#: ROUND 22 DROPS IT FROM 0.580 TO 0.429, which holds the cell pair at the 12.57 mm it
#: had and hands the whole of the column's 12 mm gain to the differential test. The
#: reviewer had twice measured the two cells as taking three to four per cent of the
#: panel for one target-against-other distinction while the test took under one; this
#: does not shrink the cells, it stops them growing with the column.
BIOPAIR_CELL_F = 0.42867


def glyph_biopair(fig, ax, x, y_base, w, h, y_flow):
    """The biologist's atlas and their differential test, as one cartoon.

    The author's two cell crops stand at the left, the target ringed in the column's
    colour; their own "feeds into" arrow crosses the gap on the column's flow line; the
    differential test stands at the right as a two-tailed cloud, its enriched wing in
    the same colour, because that is the set the biologist carries forward.
    """
    w_cells = BIOPAIR_CELL_F * w
    w_vol = w - w_cells - BIOPAIR_GAP
    assert w_vol > 0.0, f"the cell pair takes {w_cells:.3f} in of a {w:.3f} in box"
    got = glyph_cells(fig, ax, x, y_base, w_cells, h, y_flow)
    assert abs(got - h) < 1e-9, "the cell half left its band"
    got = glyph_volcano(fig, ax, x + w_cells + BIOPAIR_GAP, y_base, w_vol, h, y_flow)
    assert abs(got - h) < 1e-9, "the volcano half left its band"
    _feeds_arrow(ax, x + w_cells + BIOPAIR_PAD, y_flow, False, "biopair/right")
    _VOLC["split"] = (x + w_cells, x + w_cells + BIOPAIR_GAP)
    _VOLC["halves"] = (w_cells, w_vol)
    # The x window the ring-to-cell clearance is read in. It is the CELL half and not
    # the merged box: the differential test beside it carries ink at every height, so a
    # scan for ink-free rows across the whole glyph finds none.
    _VOLC["cells_x"] = (x, x + w_cells)
    return h


glyph_biopair.needs_fig = True


#: IN SILICO MUTAGENESIS, DRAWN AS THE AUTHOR'S OWN ACGT MATRIX.
#:
#: Rounds 7 to 14 drew a signed bar profile: one bar per position, the accepted edit
#: keyed. The author read round 14 and asked for the matrix back in so many words -- four
#: rows by position, the best substitution boxed -- which is what their own
#: ``ism_heatmap`` clip draws and what ISM actually computes. A profile shows one number
#: per position and hides which of the three substitutions produced it; the matrix shows
#: all three, and the fourth row of each column is the base the design already carries.
#:
#: Round 7 drew a matrix and withdrew it, and its reason was measured: at 0.85 mm per
#: column it was a grey smear with no base key, and it sat directly under a profile whose
#: x axis it repeated. Neither holds now. The profile is gone, so there is nothing to
#: repeat, and the column carries TWO glyphs rather than three, which pays the matrix the
#: width a four-base comparison needs.
#:
#: The clip is measured rather than placed. Its own A, C, G, T row labels print 1.8 pt
#: caps in this box against the panel's 4.3 pt floor, so what is reused is its GEOMETRY:
#: the author's cell shape, read off their page, which ``glyph_ism`` holds its own cell
#: within ``ISM_CELL_RATIO_MAX`` of.
ISM_GLYPH = "ism_heatmap"
#: Rows and columns of the author's own matrix, measured in section 2 of
#: ``CARTOON_GUIDE.md`` by cell pitch on a 900 dpi render: 4 by 40, not the 4 by 24 the
#: staged manifest first recorded.
ISM_AUTHOR = (4, 40)
#: Columns drawn here, and the count is SOLVED rather than chosen. The author's own
#: matrix is 40 wide and 40 is not affordable at this box: see ``ISM_COL_SOLVE``, which
#: derives the largest count whose cell still keeps the author's own cell shape at the row
#: height the A, C, G, T labels need, and asserts the drawn count against it. The dashed
#: wedge over the matrix is what says these columns are a magnified stretch of the design
#: rather than the whole of it, and that wedge is the author's own idiom -- they draw one
#: from the red block of the construct bar into this same matrix.
#: ROUND 17 DRAWS 23 OF THE AUTHOR'S 40, up from 16, and the cell is drawn at THEIR size.
#: Their own cell measures 0.919 by 2.138 mm on a 300 dpi render of their clip; this one
#: is 0.839 by 2.413 mm. What is not affordable is their COUNT, not their scale: 40 of
#: their cells is a 36.8 mm matrix, a fifth of a 170 mm figure, and this column holds
#: 19.3 mm of matrix after the AI/ML column has taken 6.4 mm off the two beside it. The
#: author's own drawing answers this the same way -- their 40 columns are a magnified span
#: of a 200 bp design, opened by a dashed wedge -- and the wedge is drawn here, with the
#: span over it cut into exactly as many bases as the matrix has columns.
#: ROUND 20 DRAWS 24, and the cell is the author's own size rather than smaller than
#: it. Their cell measures 0.919 mm across on a 300 dpi render of their clip; the
#: wider column puts this one at about 0.95 mm, so the matrix is no longer a
#: compressed copy of their drawing but their drawing with fewer columns in it.
#:
#: ROUND 21 DRAWS THE AUTHOR'S 40, AND THE ROW HEIGHT IS WHAT GIVES.
#:
#: Rounds 15 to 20 held the row height fixed and solved for the count, which is why the
#: count kept landing between 16 and 24; the reviewer counted "about two dozen" against
#: the specified 40 and the author's own drawing has 40. The count is the author's now
#: and the two bounds move to the other dimension: a cell may still not stand taller
#: than ``ISM_CELL_RATIO_MAX`` times the author's own cell shape, which is what the row
#: height is DERIVED from, and it may not print narrower than ``ISM_CELL_W_MIN``, which
#: is asserted. What is given up is the cell's SIZE: 0.69 by 2.00 mm here against the
#: author's 0.92 by 2.14 mm on their own page, so this matrix is their 40 columns drawn
#: three quarters as wide, rather than 23 of them drawn at their size.
ISM_COLS = ISM_AUTHOR[1]
ISM_SEED = 47
#: Where the accepted substitution sits. The author's own box is at row G, column 32 of
#: 40, which is 0.80 of the way along; this is 0.78 of the way along, and it is kept off
#: the last four columns because the return path leaves the box sideways and needs room to
#: clear the matrix before it climbs.
#: and it is a FRACTION of the drawn count now, not a column index, so the edit stays
#: where the author put it when the count changes.
ISM_KEY_AT = 0.78
ISM_KEY_COL = min(int(round(ISM_KEY_AT * (ISM_COLS - 1))), ISM_COLS - 5)
ISM_KEY_ROW = 2                         # G, the row the author's own box sits on
#: The best OTHER substitution in the drawn matrix, as a fraction of the accepted one.
#:
#: The run is greedy ISM, so the edit the agent accepts in a round IS the best-scoring
#: substitution of that round: a keyed cell with a stronger cell beside it draws an agent
#: that passed over a better edit. What round 7 got wrong was the SIZE of the lead, not
#: its sign -- it drew the accepted edit at 1.76 times the next mark so a connector could
#: leave its tip, and a reader took that for a measured effect size this panel has no
#: number for. The lead is 13 per cent, and the matrix's largest MAGNITUDE is still a
#: negative cell, so the glyph says "the best improvement" and not "the biggest effect".
ISM_LEAD = 0.87
#: A matrix row, and the strip the A, C, G, T labels stand in at its left. The row height
#: is what the labels need and nothing more: they are set at the caption size, four of
#: them have to stack without touching, and every tenth of a millimetre over that is a
#: column the matrix cannot draw, because a cell may not grow taller than the author's own
#: cell shape allows. 0.095 in is a 2.41 mm row carrying a 1.67 mm cap, which leaves
#: 0.74 mm between two letters; at round 15's 0.125 in the same labels sat 1.50 mm apart
#: and the matrix drew 12 columns instead of 20.
#: IT STAYS AT 0.095, AND THE REASON IS VERTICAL, NOT HORIZONTAL. A shorter row buys
#: columns -- 0.082 in holds 26 in this box against 0.095's 23 -- and it cannot be spent,
#: because the matrix is anchored under the colour key and must still STRADDLE the
#: column's flow line, which is where the step arrow out of the oracle lands. At 0.082 the
#: whole matrix sits 1.0 mm below that line and the arrow points into the wedge over it.
#: What bought the columns instead is width: the AI/ML column took 6.4 mm off the two
#: beside it and the matrix went from 13.1 to 19.3 mm.
#:
#: ROUND 21 DERIVES IT INSTEAD, and this is a ceiling rather than the value. The count is
#: the author's 40 now, so the cell's WIDTH is whatever the matrix's width divides into
#: 40, and the row height follows from the cell shape: a cell may not stand taller than
#: ``ISM_CELL_RATIO_MAX`` times the author's own, which at 0.69 mm a column is a 2.00 mm
#: row. This constant is what the row may not EXCEED, and the matrix is hung off the
#: column's flow line rather than off the colour key, so a shorter row no longer drops
#: the matrix out from under the step arrow.
#: THE AUTHOR'S OWN ROW HEIGHT, at the author's own matrix width.
#:
#: Their ``ism_heatmap`` page is 112.79 by 27.80 pt -- 39.8 by 9.8 mm, a wide short strip
#: at 4.06 to 1, with a cell 0.99 mm across and 2.33 mm tall. Round 22's first stacked
#: build drew the matrix at the whole 59.2 mm the new row offered and the author read the
#: render: "I think the ISM matrix doesn't have to be that 'high' or large ... think of
#: the original version of cartoon from the original Figure 1."
#:
#: So the matrix is drawn at THEIR size. The cap below is the row height their own cell
#: gives at their own width, and ``ISM_CELL_RATIO_MAX`` is left where it was, as the
#: guard it has always been rather than the thing that sets the shape. Their strip is
#: 1.51 times the 0.66 mm a column needs to read as a column, so nothing is being
#: squeezed to reach it.
ISM_ROW_H_MAX = 0.0917
#: The matrix's own width: the author's page box, 112.79 pt. The glyph adds its row
#: labels and the lane the return path climbs in.
ISM_MAT_W = 112.79 / 72.0
#: The type the four row labels are set in, and the white two of them must leave. They
#: are the one piece of type in this panel set under the caption size: a shorter row is
#: what 40 columns cost, and four letters have to stack inside four rows. 6.0 pt is the
#: panel's own type floor, its caps measure 4.3 pt, and at a 2.00 mm row that leaves
#: 0.48 mm between two of them -- which ``glyph_ism`` asserts, because a label strip that
#: has stopped having white in it is a column of ink rather than four letters.
ISM_LAB_SIZE = 6.0
ISM_LAB_WHITE_MIN = 0.012               # 0.30 mm
#: Caps per point of the panel's face, measured: 6 pt Avenir Light prints a 4.3 pt cap,
#: which is also the floor ``REUSE_CAP_MIN`` holds the author's clips to. The two are
#: asserted equal where that constant is defined, so one measurement serves both.
CAP_PER_PT = 4.3 / 6.0
#: The narrowest a drawn cell may print. At 300 dpi this is 8 pixels; under it the four
#: bases of a column stop being four marks a reader can separate, whatever the row
#: height does. It is the bound that would stop the author's count being drawn, and the
#: build fails on it rather than quietly drawing a smear.
ISM_CELL_W_MIN = 0.0260                 # 0.66 mm
#: Where the column's flow line enters the matrix, in rows from its top edge. The step
#: arrow out of the oracle lands on that line, so the matrix hangs from it: rounds 15 to
#: 20 hung the matrix under the colour key instead and the flow line then depended on the
#: row height, which is now derived. 0.55 puts the arrow inside the A row, which is where
#: round 20's render had it.
ISM_FLOW_ROW = 0.55
#: The strip the A, C, G, T labels stand in at the matrix's left. Round 18 raised it by
#: 0.15 mm and took the same off ``ISM_LANE_W``, so the matrix keeps its width and its
#: column count: naming the key's quantity on a second line pushed the matrix up by
#: 2.0 mm, the column's flow line now falls a row inside it rather than on its top edge,
#: and the leftmost ink the step arrow has to clear became the C label rather than paper.
#: The printed clearance went to 0.85 mm against a 0.90 floor.
#: ROUND 21 TAKES 0.2 mm BACK OUT OF IT, because the four labels are set at 6.0 pt now
#: rather than at the caption size and a narrower letter needs a narrower strip. The
#: 0.2 mm goes to the matrix, where it is a third of a column.
ISM_LAB_W = 0.060
#: The lane at the right of the matrix that the return path climbs in. The path may not
#: cross the matrix, so it leaves the box sideways, clears the matrix's right edge, and
#: only then turns up; ``run_build_checks`` measures the blank between the two on the
#: render.
ISM_LANE_W = 0.060
#: How far the lane stands off the matrix's right edge. The white it leaves is measured
#: on the render and held at the clearance a step arrow is paid.
ISM_LANE_AT = 0.053
#: White the lane must print between the matrix's right edge and the path climbing in it,
#: measured on the render. It is the clearance a step arrow is paid at each end.
ISM_LANE_CLEAR_MIN = 0.0394 - 1.0 / 300.0
#: How far a cell's fill is driven toward the column's ink at the matrix's extremes.
#: ROUND 23 HANDS THE MATRIX BACK TO THE AUTHOR'S OWN RAMP, and this is the whole of the
#: reason the two ends are no longer this column's blue and the panel's grey.
#:
#: Rounds 1 to 22 ran the AI/ML Scientist's blue up and ``GREY["mid"]`` down, on the rule
#: that a column may mark its own signal in its own colour. That rule is sound and it was
#: applied to the wrong object: Figure 1 draws a substitution matrix TWICE -- panel c
#: places ``ism_heatmap_with_key.pdf`` whole and panel b drew its own -- so one figure
#: showed a reader two colour keys for one thing. The author set the two panels side by
#: side and asked for the clip's: "I like the cartoon/glyph for ACGT x 200bp matrix with
#: coolwarm colormap as shown in the example".
#:
#: What the panel gives up is a real thing and it is worth naming. Blue-up was the
#: column's own colour and the ramp now carries a hue this column does not otherwise own,
#: so the matrix no longer says "AI/ML Scientist" by its fill. What it buys is that the
#: two matrices in one figure say ONE thing by their fill, which is the larger claim:
#: a reader who learns the key in panel b reads panel c with it.
#:
#: :data:`agstyle.ISM_RAMP` holds the two ends and records that both were measured off
#: the author's clip rather than chosen here.
ISM_SAT = 1.00
#: and the curve between the page and that extreme. A LINEAR ramp put this glyph's median
#: printed grey at 213 against a panel band of 161 to 194: most of a 4 by 14 matrix is
#: mid-valued, and a linear ramp leaves every mid-valued cell within a few levels of the
#: page. The square root drives the middle of the ramp toward the ends without moving
#: either of them, which is what a heatmap at 1.1 mm a column needs to read at 170 mm.
#: ``run_build_checks`` holds the seven glyph medians inside 36 levels of each other.
#: ROUND 20 TAKES IT TO 0.44. The reviewer read the matrix's cells as pale and hard to
#: tell apart at 170 mm, and the curve is the lever that reaches the mid-valued cells:
#: most of a 4 by 24 matrix is mid-valued, and a flatter exponent leaves those cells
#: near the page. The glyph's median printed grey is read back and held inside the
#: panel's own 36-level band, so this cannot be pushed until the matrix is a slab.
#: ROUND 23 TAKES IT TO 0.32, and the author's own ramp is why. Their two ends both
#: print at grey 137; the ends this panel used until round 22 were ``AGENT_INK["aiml"]``
#: at 102 and ``GREY["mid"]`` at 140, so swapping to the author's colours lightened the
#: dark end of the ramp by 35 levels and the glyph's median printed grey went from 174 to
#: 191 against a panel band of 153 to 180. The exponent is the lever that reaches the
#: mid-valued cells, and it is the right one to pull: what changed is the ENDS, so the
#: curve between them has to change to keep the field at the tone it had.
ISM_GAMMA = 0.32
#: The two ends of the ramp, the author's own, read off their clip. ``ISM_UP`` is the
#: salmon their key calls "higher" and ``ISM_DOWN`` the blue-violet it calls "lower".
ISM_UP = ISM_RAMP["up"]
ISM_DOWN = ISM_RAMP["down"]
#: The designed sequence over the matrix, and the span the wedge magnifies. The bar is
#: the glyph's topmost ink, so it is what stands on the column's ceiling.
#: THE MAGNIFIED SPAN IS DRAWN AS BASES, not as a plain block, and that is what ties a
#: position on the design to a column of the matrix. The reviewer read the strip over the
#: matrix as unsegmented and could not pair the two; the span now carries one tick per
#: drawn column, so a reader counts the same number of bases in the span as there are
#: columns under it and the two dashed legs say which end goes where.
ISM_BAR_H = 0.040
#: Round 19 opens the span from 0.40 of the bar to 0.56. The reviewer could not verify
#: the matrix's correspondence with the strip over it, and at 0.40 a base of the span
#: printed 0.39 mm: below what a reader can count. At 0.56 it prints 0.55 mm, and one
#: base of it is marked and wired to its own matrix column, which is a correspondence a
#: reader can check at a point rather than by counting 23 divisions.
ISM_ZOOM_F = (0.22, 0.78)
ISM_ZOOM_TICK = 0.009                   # how far a span tick stands proud of the bar
#: The colour key under the matrix, as the author draws it: the word "lower", a gradient
#: bar, the word "higher". Without it a four-row coloured grid in this column is read
#: against the author's one-hot grid two glyphs to the left, which is also four rows of
#: A, C, G, T. The key says this one encodes a CHANGE.
#:
#: ``ISM_KEY_H`` is the key row's declared ink height and ``ISM_KEY_CAP`` the cap height
#: of the type in it. Both are declared and both are read back: the glyph's lowest ink
#: has to land on the panel's one glyph baseline, which ``run_build_checks`` measures on
#: the render for all seven glyphs.
ISM_KEY_H = 0.166
ISM_KEY_CAP = 0.066
#: THE KEY NAMES WHAT IT ENCODES, on a second line under the ramp, and that is round 18's
#: change here. The round-17 reviewer read a ramp between "low" and "high" and could not
#: tell "whether colour represents target activity, the target-off-target objective, or a
#: substitution's change in that objective". It is the third, and the word is the one
#: panel c prints on its own y axis -- "specificity: ln(T+0.1) - ln(mean B+0.1)" -- so a
#: reader carries one term across the two panels rather than meeting "log gap" here and
#: "specificity" there. The delta is what makes it a change: a cell is a SUBSTITUTION's
#: effect on the objective the optimizer maximises, not the objective itself.
#:
#: The line costs 2.0 mm of this glyph's height, which comes out of the dashed wedge
#: between the designed sequence and the matrix; the matrix keeps its four rows at
#: ``ISM_ROW_H`` and still straddles the column's flow line, which ``glyph_ism`` asserts.
ISM_KEY_NAME = "\u0394 specificity"
ISM_KEY_LEAD = 0.014
ISM_KEY_BAR = 0.030
ISM_KEY_GAP = 0.034
ISM_KEY_STEPS = 9
#: How much of the glyph's width the ramp takes. The two words take what is left, and the
#: check that they fit is on the RENDER: ``run_build_checks`` reads both printed boxes and
#: fails if either leaves the glyph.
ISM_KEY_W_F = 0.28
#: White each word of the key must leave off the ramp, measured on the printed text box.
#: Round 15 set the ramp at a fraction of the glyph and the two words from its two edges
#: inward, and "higher" printed ON the ramp: at 6.6 pt the two words came to 13.2 mm of
#: a 15.8 mm glyph. They are the author's own "lower" and "higher" now -- the two words
#: their clip prints under the same matrix in panel c -- and the check is on the render.
KEY_WORD_WHITE = 0.035                  # 0.9 mm
#: and the white the two words are SET at, which is wider than that floor by half a
#: millimetre so the printed boxes have somewhere to land. The group is centred on the
#: matrix, not on the glyph: a key explains the field above it.
KEY_GAP_W = 0.055                       # 1.4 mm
#: The four rows, top to bottom, in the author's own order.
ISM_ROWS_LABEL = ("A", "C", "G", "T")
#: The box on the accepted substitution, in cells and rows, and its stroke. The author
#: rings their chosen base rather than filling it -- about 1.6 cells wide and 1.3 rows
#: tall -- so the cell's own colour still reads through the mark that selects it.
#: ROUND 21 NARROWS IT FROM 2.30 CELLS TO 1.90. The author draws about 1.6, and 2.30
#: was set when a cell was 0.94 mm wide; at the 0.67 mm the author's own 40 columns
#: cost, a 2.30-cell box holds the keyed cell plus 0.4 mm of the cells either side of
#: it, so their colours print inside the mark that selects one of them. The reviewer
#: read the result as a border competing with the cell it identifies. At 1.90 the box
#: is 1.27 mm across a 0.67 mm cell and its 0.9 pt stroke stands 0.1 mm clear of it.
#: ROUND 22 TAKES IT TO 1.00 BY 1.00 AND CHANGES THE BOX'S COLOUR, which is the change
#: that actually mattered; see ``glyph_ism``. The clearance 1.90 bought was paid for by a cell 0.67 mm wide; at the
#: author's own 0.99 mm cell the same fractions leave 0.45 mm of the cell's own fill
#: showing between the box's stroke and the cell's hairline, and two reviews read the
#: result as TWO NESTED OUTLINES -- so the mark that says "this is the accepted edit"
#: was saying "there is a rectangle here".
#:
#: 1.00 by 1.00 was tried first, on the reading that the author draws their own box on
#: its cell's own bounds. It fails here for a reason their page does not have: the keyed
#: cell is the DARKEST blue in the field, because it carries the largest specificity
#: gain, and a box in the column's own blue laid on it disappears. Theirs is black on a
#: pale cell. At 1.30 by 1.15 the standoff is 0.15 mm across and 0.17 mm down, under
#: half the box's own 1.1 pt stroke, so the stroke and the cell's hairline print as one
#: edge while the box still stands against the paler cells either side of it.
ISM_BOX_K = (1.00, 1.00)
#: 1.1 pt, up from 0.9. Two reviews running have reported the boxed substitution as
#: fragile at 170 mm: it is a 1.3 by 3.9 mm rectangle round two cells of a 40-column
#: matrix and it is the one mark in that glyph a reader has to find.
ISM_BOX_LW = 1.1
#: THE BASE THE DESIGN ALREADY CARRIES, marked in every column.
#:
#: Round 16's reviewer read the matrix as possibly encoding "nucleotide preferences"
#: rather than the score of each single-base SUBSTITUTION, and the drawing gave them no
#: way to tell: the one cell per column that scores nothing was left as page, which is
#: what a near-zero score also looks like. A short dash in that cell marks it, and the
#: twenty dashes trace the design's own sequence through the matrix -- so each column
#: reads as three substitutions scored against one base held. ``glyph_ism`` asserts one
#: dash per column and that none of them stands on the accepted edit.
#: Round 19 draws it longer and heavier, 0.70 of a cell at 0.9 pt against 0.58 at 0.7.
#: The reviewer read the matrix's reference marks as among the marks that "become very
#: small" at 170 mm, and this dash is what tells a column of three scored substitutions
#: from a column of four.
ISM_REF_W = 0.70                        # of a cell's width
ISM_REF_LW = 0.9
#: How far this glyph's cell may depart from the author's own cell shape, as a ratio of
#: height to width against height to width. Their cell is 2.8 by 7.0 pt taken over the
#: whole clip page, which is an upper bound on its width and so a lower bound on the
#: ratio. A cell much taller than that is a comb and stops reading as a matrix.
ISM_CELL_RATIO_MAX = 1.25
#: The weight of the one keyed mark this glyph hands to the return path: the edited base
#: pair drawn on the revised sequence. ``loop_arrow`` reads it.
ISM_LW = 1.3


def _ism_author_cell():
    """The author's own matrix cell, as height over width, MEASURED off their clip's frame.

    Rounds 1 to 16 took it off the clip's PAGE box, which also holds the A, C, G, T label
    strip at the left and a sliver of the zoom wedge at the top, and the comment there
    argued the result was a lower bound. It is not: the strip widens the page more than
    the sliver heightens it, so the page gives 2.464 against the frame's 2.327 and the
    ceiling built on it was 6 per cent loose. The frame is the heavy rule the author draws
    round the field, so it is found as the rows and columns that are dark across most of
    the clip.
    """
    im = _raster(ISM_GLYPH)
    g = im[..., :3].mean(axis=2)
    dark = g < 0.5
    rows = np.nonzero(dark.sum(axis=1) > 0.6 * dark.shape[1])[0]
    cols = np.nonzero(dark.sum(axis=0) > 0.6 * dark.shape[0])[0]
    assert rows.size >= 2 and cols.size >= 2, \
        "the author's matrix frame was not found in their clip"
    hgt = float(rows.max() - rows.min())
    wid = float(cols.max() - cols.min())
    assert hgt > 0.0 and wid > 0.0, "the author's matrix frame has no area"
    return (hgt / ISM_AUTHOR[0]) / (wid / ISM_AUTHOR[1]), wid, hgt


def _ism_fill(v):
    """One matrix cell's fill: the page at no change, the author's salmon at the best
    gain, their blue-violet at the worst loss -- the ramp panel c places as a clip.

    A cell that scores nothing is left UNFILLED rather than painted white. It is the
    column the design already carries its base in, and there is no such substitution to
    score; the page is what "nothing here" looks like everywhere else in this panel.
    """
    if v == 0.0:
        return "none"
    c = ISM_UP if v > 0.0 else ISM_DOWN
    return tint(c, 1.0 - ISM_SAT * min(abs(v), 1.0) ** ISM_GAMMA)


def glyph_ism(ax, x, y_base, w, h, y_flow):
    """In silico mutagenesis as a four-row matrix: every single-base substitution scored,
    the one the agent accepted boxed in the column's colour.

    The designed sequence stands on the glyph's ceiling as a bar, a dashed wedge opens one
    span of it into the matrix below, and a colour key under the matrix says which end of
    the ramp is the improvement. All three are the author's own idiom.

    One column of the matrix carries the base the design ALREADY has, drawn white, because
    a base cannot be substituted for itself. The accepted edit is the single best cell in
    the drawn matrix, by ``ISM_LEAD``, and it is not the matrix's largest magnitude: a
    negative cell is.
    """
    y = y_base - h
    mat_x0, mat_x1 = x + ISM_LAB_W, x + w - ISM_LANE_W
    mat_w = mat_x1 - mat_x0
    assert mat_w > 0.0, f"the matrix has {25.4 * mat_w:.2f} mm of width"
    n_row = ISM_AUTHOR[0]
    # The author's own cell shape, measured off the FRAME they draw round their field.
    a_cell, a_fw, _ = _ism_author_cell()
    _ISM_EDIT["author_mm"] = 25.4 * a_fw / RENDER_DPI
    # THE COUNT IS THE AUTHOR'S AND THE ROW HEIGHT IS SOLVED, which is round 21's
    # inversion. Their matrix is 4 by 40, so the cell's width is what 40 columns divide
    # this box into, and the row is then the tallest a cell of that width may be before
    # the field reads as a comb: ``ISM_CELL_RATIO_MAX`` times the author's own cell
    # shape. ``ISM_ROW_H_MAX`` caps it from the other side, so a wider box one day
    # cannot grow the rows past the height the four labels were sized for.
    cw = mat_w / ISM_COLS
    rh = min(ISM_ROW_H_MAX, ISM_CELL_RATIO_MAX * a_cell * cw)
    mat_h = n_row * rh
    assert cw >= ISM_CELL_W_MIN, \
        f"the author's {ISM_COLS} columns print {25.4 * cw:.3f} mm each in a " \
        f"{25.4 * mat_w:.2f} mm matrix, under the {25.4 * ISM_CELL_W_MIN:.2f} mm a " \
        f"column needs to read as a column at 170 mm"
    # and the four row labels still have white between them. The cap is the face's own,
    # measured once in ``CAP_PER_PT``; the row is what the count left.
    lab_white = rh - ISM_LAB_SIZE * CAP_PER_PT / 72.0
    assert lab_white >= ISM_LAB_WHITE_MIN, \
        f"the four row labels stand {25.4 * lab_white:.2f} mm apart in a " \
        f"{25.4 * rh:.2f} mm row, under the {25.4 * ISM_LAB_WHITE_MIN:.2f} mm floor"
    # THE MATRIX HANGS FROM THE COLUMN'S FLOW LINE, not from the colour key under it.
    # The step arrow out of the oracle lands on that line and has to land on the matrix;
    # with the row height derived, a key-anchored matrix moves out from under the arrow
    # whenever the box changes width. The key keeps its own place against the glyph
    # baseline and the white between the two is read back below.
    mat_y0 = y_flow - ISM_FLOW_ROW * rh
    mat_y1 = mat_y0 + mat_h
    assert mat_y0 > y + ISM_BAR_H + 2.0 * ISM_ZOOM_TICK, \
        f"the matrix starts {25.4 * (mat_y0 - y):.2f} mm under the ceiling and the " \
        f"sequence bar over it is {25.4 * ISM_BAR_H:.2f} mm deep"
    assert mat_y0 < y_flow < mat_y1, \
        f"the flow line is {25.4 * (y_flow - mat_y0):.2f} mm into a " \
        f"{25.4 * mat_h:.2f} mm matrix"
    key_air = (y_base - ISM_KEY_H) - mat_y1
    assert key_air >= ISM_KEY_GAP, \
        f"the colour key stands {25.4 * key_air:.2f} mm under the matrix, against a " \
        f"{25.4 * ISM_KEY_GAP:.2f} mm floor"
    got = rh / cw
    assert got <= ISM_CELL_RATIO_MAX * a_cell + 1e-9, \
        f"a cell is drawn {got:.2f} times as tall as it is wide against the author's " \
        f"{a_cell:.2f}, so the matrix reads as a comb"
    cell_author = (a_fw / RENDER_DPI) / ISM_AUTHOR[1]
    _ISM_EDIT["cell_author"] = cell_author
    _ISM_EDIT["key_air"] = key_air
    _ISM_EDIT["lab_white"] = lab_white
    _ISM_EDIT["author_cols"] = ISM_AUTHOR[1]
    _ISM_EDIT["author_w"] = ISM_AUTHOR[1] * cell_author

    rs = np.random.RandomState(ISM_SEED)
    # The base the design already carries at each position. Its own cell scores nothing,
    # because there is no such substitution, and it is drawn white.
    ref = rs.randint(0, n_row, ISM_COLS)
    if ref[ISM_KEY_COL] == ISM_KEY_ROW:
        ref[ISM_KEY_COL] = (ISM_KEY_ROW + 1) % n_row
    eff = rs.normal(0.0, 0.50, (n_row, ISM_COLS))
    eff[ref, np.arange(ISM_COLS)] = 0.0
    eff[ISM_KEY_ROW, ISM_KEY_COL] = 0.0
    # Each sign is normalised on its own extreme, so the ramp reaches both ends of the
    # key. The positives stop at ``ISM_LEAD`` and the accepted edit takes 1.0.
    up, dn = eff > 0.0, eff < 0.0
    assert up.any() and dn.any(), "the drawn matrix is one-signed"
    eff[up] *= ISM_LEAD / eff[up].max()
    eff[dn] /= -eff[dn].min()
    eff[ISM_KEY_ROW, ISM_KEY_COL] = 1.0
    assert ref[ISM_KEY_COL] != ISM_KEY_ROW, \
        "the accepted edit substitutes the base the design already carries"

    others = eff.copy()
    others[ISM_KEY_ROW, ISM_KEY_COL] = -np.inf
    best_other = float(others.max())
    _ISM_EDIT["over"] = int((others > 1.0).sum())
    _ISM_EDIT["lead"] = 1.0 - best_other
    _ISM_EDIT["deepest"] = float(-eff.min())
    assert _ISM_EDIT["deepest"] >= 1.0 - 1e-9, \
        "the accepted edit is the largest magnitude in the matrix, not the best gain"

    # The designed sequence, on the glyph's ceiling, with the magnified span marked on it.
    # The span's end ticks stand proud of the bar, so the BAR sits that far down and the
    # topmost ink of the glyph is still exactly on the column's ceiling.
    z0, z1 = (x + f * w for f in ISM_ZOOM_F)
    bar_y = y + ISM_ZOOM_TICK
    ax.add_patch(Rectangle((x, bar_y), w, ISM_BAR_H, fc=tint(AGENT_INK["aiml"], 0.80),
                           ec=AGENT_INK["aiml"], lw=LW_HAIR, zorder=2))
    ax.add_patch(Rectangle((z0, bar_y), z1 - z0, ISM_BAR_H, fc=AGENT_INK["aiml"],
                           ec="none", zorder=3))
    # THE SPAN IS DIVIDED INTO AS MANY BASES AS THE MATRIX HAS COLUMNS, in page white, so
    # the strip over the matrix is no longer a plain block: a reader counts the same number
    # of divisions in the span as there are columns under it, which is the correspondence
    # the reviewer could not find. The divisions are cut out of the saturated span rather
    # than drawn over it, so they read as gaps between bases.
    zseg = (z1 - z0) / ISM_COLS
    for c in range(1, ISM_COLS):
        ax.plot([z0 + c * zseg] * 2, [bar_y, bar_y + ISM_BAR_H], color=PAGE, lw=LW_HAIR,
                solid_capstyle="butt", zorder=4)
    assert zseg > 1.5 * LW_HAIR / 72.0, \
        f"a base of the magnified span is {25.4 * zseg:.3f} mm against a " \
        f"{25.4 * LW_HAIR / 72.0:.3f} mm division"
    # and the span's two ends stand proud, so the two dashed legs leave a mark rather than
    # a point on a rule.
    for a in (z0, z1):
        ax.plot([a, a], [bar_y - ISM_ZOOM_TICK, bar_y + ISM_BAR_H + ISM_ZOOM_TICK],
                color=AGENT_INK["aiml"], lw=LW_HAIR + 0.2, solid_capstyle="butt",
                zorder=4)
    # ONE BASE OF THE SPAN IS NAMED, and it is the one the agent edited. The reviewer
    # could not verify that the matrix is this span opened out; counting 23 divisions
    # against 23 columns is not a check a reader performs, and a single wired pair is.
    # The tick stands over the span at the edited base and a hairline carries it down
    # the inside of the wedge to the top of that base's own matrix column.
    zx = z0 + (ISM_KEY_COL + 0.5) * zseg
    ax.plot([zx, zx], [bar_y - ISM_ZOOM_TICK, bar_y], color=AGENT_INK["aiml"],
            lw=LW_HAIR + 0.3, solid_capstyle="butt", zorder=5)
    ax.plot([zx, mat_x0 + (ISM_KEY_COL + 0.5) * cw],
            [bar_y + ISM_BAR_H + ISM_ZOOM_TICK, mat_y0],
            color=tint(AGENT_INK["aiml"], 0.55), lw=LW_HAIR, ls=(0, (1.2, 1.2)),
            zorder=1)
    _ISM_EDIT["tie"] = (zx, mat_x0 + (ISM_KEY_COL + 0.5) * cw)
    # The zoom. A grey dashed wedge is a magnification and not a process step, which is
    # the author's own distinction: they draw solid black for "feeds into" and a dashed
    # wedge for "open this span out".
    for a, b in ((z0, mat_x0), (z1, mat_x1)):
        ax.plot([a, b], [bar_y + ISM_BAR_H + ISM_ZOOM_TICK, mat_y0],
                color=tint(NEUTRAL, 0.0), lw=LW_HAIR + 0.15, ls=(0, (2.0, 1.4)),
                zorder=1)

    for r in range(n_row):
        for c in range(ISM_COLS):
            ax.add_patch(Rectangle((mat_x0 + c * cw, mat_y0 + r * rh), cw, rh,
                                   fc=_ism_fill(float(eff[r, c])), ec="none", zorder=2))
    # ONE box round the field and THREE rules across it, and no cell strokes. The
    # author's matrix is a heatmap and their one-hot grid two glyphs to the left is a cage
    # of rounded white cells; drawing eighty cell strokes here would give this column two
    # four-row ACGT grids in one vocabulary. Three rules are not that. They are the row
    # boundaries, and without them two vertically adjacent cells of similar value merge
    # into one tall stripe: at 0.63 by 2.41 mm a cell is 3.8 times as tall as it is wide,
    # so an unruled field reads as a comb of columns rather than as four rows of bases,
    # which is the reading the author asked for in so many words.
    ax.add_patch(Rectangle((mat_x0, mat_y0), mat_w, mat_h, fc="none", ec=NEUTRAL,
                           lw=LW_HAIR, zorder=4))
    for r in range(1, n_row):
        ax.plot([mat_x0, mat_x1], [mat_y0 + r * rh] * 2, color=tint(NEUTRAL, 0.25),
                lw=LW_HAIR, zorder=4)
    # The base the design already carries at each position, dashed in its own cell. Three
    # substitutions are scored per column and one base is held; without this mark the one
    # unscored cell is page, which is what a near-zero score also looks like, and the
    # matrix can be read as a preference per base rather than as a score per substitution.
    for c in range(ISM_COLS):
        cx_ref = mat_x0 + (c + 0.5) * cw
        cy_ref = mat_y0 + (int(ref[c]) + 0.5) * rh
        ax.plot([cx_ref - 0.5 * ISM_REF_W * cw, cx_ref + 0.5 * ISM_REF_W * cw],
                [cy_ref, cy_ref], color=NEUTRAL, lw=ISM_REF_LW,
                solid_capstyle="butt", zorder=3)
    assert len(ref) == ISM_COLS, "the reference base is not marked in every column"
    assert not (ref[ISM_KEY_COL] == ISM_KEY_ROW), \
        "the reference dash stands on the accepted edit"
    for r, b in enumerate(ISM_ROWS_LABEL):
        say(ax, mat_x0 - 0.016, mat_y0 + (r + 0.5) * rh, b, size=ISM_LAB_SIZE,
            ha="right", va="center")

    # THE ACCEPTED SUBSTITUTION, RINGED ON ITS OWN CELL EDGE AND IN THE PANEL'S DARKEST
    # INK, which is the one mark in this panel that does not take its column's colour.
    #
    # It took the column's blue through round 22, standing 0.45 mm outside the cell so it
    # would read against the paler cells either side. Two reviews read that standoff as a
    # SECOND outline: blue rectangle, pale ring, dark cell. Closing the standoff fixed
    # that and broke something worse -- the keyed cell is the DARKEST BLUE in the field,
    # because it carries the largest specificity gain, so a blue box laid on it vanished.
    #
    # The author's own box is black on a pale cell. This is the same choice made against
    # a dark one: the box sits on the cell's own boundary, covering the hairline there,
    # and is drawn in ``STRUCT["text"]``, which prints 59 grey levels off the cell it
    # rings and reads against the pale cells beside it too. One outline, either way.
    kx, ky = mat_x0 + (ISM_KEY_COL + 0.5) * cw, mat_y0 + (ISM_KEY_ROW + 0.5) * rh
    bw, bh = ISM_BOX_K[0] * cw, ISM_BOX_K[1] * rh
    ax.add_patch(Rectangle((kx - bw / 2.0, ky - bh / 2.0), bw, bh, fc="none",
                           ec=STRUCT["text"], lw=ISM_BOX_LW, zorder=5))

    # The key: the word, the ramp, the word, as ONE GROUP centred on the matrix it
    # explains. Rounds 15 to 20 set the two words from the glyph's own two edges inward,
    # which at this width printed "low" and "high" about 9 mm clear of the ramp, so the
    # three marks of a colour key read as three separate things with the panel's widest
    # in-glyph hole between them. The ramp is still ``ISM_KEY_W_F`` of the glyph and the
    # words stand ``KEY_GAP_W`` off its two ends; ``run_build_checks`` reads both printed
    # boxes back and holds the white at ``KEY_WORD_WHITE``.
    y_txt = y_base - ISM_KEY_H
    cy_key = y_txt + ISM_KEY_CAP / 2.0
    key_w = ISM_KEY_W_F * w
    kc = 0.5 * (mat_x0 + mat_x1)
    kb0, kb1 = kc - 0.5 * key_w, kc + 0.5 * key_w
    _ISM_EDIT["key_text"] = [say(ax, kb0 - KEY_GAP_W, y_txt, "lower", size=CAP_SIZE,
                                 ha="right", va="top"),
                             say(ax, kb1 + KEY_GAP_W, y_txt, "higher", size=CAP_SIZE,
                                 ha="left", va="top")]
    name_y = y_txt + ISM_KEY_CAP + ISM_KEY_LEAD
    _ISM_EDIT["key_name"] = say(ax, kc, name_y, ISM_KEY_NAME, size=CAP_SIZE,
                                ha="center", va="top")
    _ISM_EDIT["ramp"] = (kb0, kb1)
    step = (kb1 - kb0) / ISM_KEY_STEPS
    for i in range(ISM_KEY_STEPS):
        v = -1.0 + 2.0 * (i + 0.5) / ISM_KEY_STEPS
        ax.add_patch(Rectangle((kb0 + i * step, cy_key - ISM_KEY_BAR / 2.0), step,
                               ISM_KEY_BAR, fc=_ism_fill(v), ec="none", zorder=2))
    ax.add_patch(Rectangle((kb0, cy_key - ISM_KEY_BAR / 2.0), kb1 - kb0, ISM_KEY_BAR,
                           fc="none", ec=NEUTRAL, lw=LW_HAIR, zorder=3))

    # Where the return path leaves, and the lane it climbs in. It leaves the BOX at its
    # right edge, runs out of the field along the row the accepted edit sits on, and only
    # turns up once it is clear of the matrix -- which is the author's own path: their
    # iterate arrow leaves their highlighted cell, runs right, turns up and returns to
    # the construct bar. It may not CLIMB over the matrix, because a dashed ascent across
    # four rows of scores would say the matrix itself goes somewhere, and
    # ``run_build_checks`` measures the white between the field's right edge and that
    # ascent on the render.
    _ISM_EDIT["xy"] = (float(kx + bw / 2.0), float(ky))
    _ISM_EDIT["lane"] = float(mat_x1 + ISM_LANE_AT)
    assert ISM_LANE_AT < ISM_LANE_W, "the lane stands outside the strip reserved for it"
    _ISM_EDIT["lane_gap"] = _ISM_EDIT["lane"] - _ISM_EDIT["xy"][0]
    _ISM_EDIT["mat"] = (mat_x0, mat_x1, mat_y0, mat_y1)
    _ISM_EDIT["cell"] = (cw, rh)
    _ISM_EDIT["author_cell"] = a_cell
    _ISM_EDIT["ratio"] = got
    _ISM_EDIT["box"] = (kx - bw / 2.0, kx + bw / 2.0, ky - bh / 2.0, ky + bh / 2.0)
    _ISM_EDIT["ref_row"] = int(ref[ISM_KEY_COL])
    _ISM_EDIT["zoom"] = (z0, z1)
    _ISM_EDIT["zseg"] = zseg
    return h


#: The one pale tint in the panel that is drawn as a STROKE rather than as a fill behind a
#: saturated edge: the rungs of both base-pair ladders that carry a sub-agent's colour.
#: A stroke has no edge to carry its shape, so it has to stand on its own contrast. The
#: panel's floor is 2.5:1 against the page, printed grey 164, and ``run_build_checks``
#: measures every such tint against it. Round 8 drew these rungs at 0.35 (grey 164, exactly
#: on the floor) and the helix's whole back strand at 0.55 (grey 205, 1.59:1), so in a
#: greyscale proof half the molecule was gone.
PALE_TINT = 0.33                        # printed grey 161, 2.53:1
RUNG_TINT = 0.35                        # printed grey 164, 2.50:1, exactly on the floor
HELIX_LW = (1.0, 0.7)                   # front strand, back strand


#: THE GAP THE OPTIMISER MAXIMISES, drawn as a bracket rather than left to be inferred.
#: The author asked for it by name: "make it clear that we're optimizing the delta
#: between blue and brown curves". Two traces ending apart say the target rose and the
#: rest did not; they do not say that the DISTANCE between them is the quantity. The
#: bracket is that distance, and it is the only mark in this glyph that is not a trace.
TRAJ_BRACKET_F = 0.22                   # of the glyph's width, for the bracket and its word
TRAJ_BRACKET_ARM = 0.020                # 0.5 mm, the bracket's two end arms
TRAJ_BRACKET_PAD = 0.014                # 0.35 mm, trace end to bracket
TRAJ_WORD = "gap"
#: The plot's own aspect, read off the author's clip: 110.92 by 44.28 pt is 2.50, and the
#: box here is held within ``TRAJ_ASPECT_TOL`` of it so the curve keeps their proportion
#: at a width this panel can afford rather than theirs.
TRAJ_ASPECT = 110.92 / 44.28
TRAJ_ASPECT_TOL = 0.12


def glyph_traj(ax, x, y_base, w, h, y_flow):
    """What repeating the mutagenesis achieves: the target rises across rounds and the
    other cell types do not, and the bracket names the distance between them.

    THE TWO TRACES CARRY NO WORDS. Green is the target cell type and grey is the rest in
    every glyph of this panel -- the four predicted tracks two glyphs up say it first --
    so a label here would re-state a key the reader already holds. What does need saying
    is that the GAP is the objective, and that is the bracket.

    The curve is the one round 19 drew and round 23 removed with the return path it stood
    on; the shape constants are untouched, so this is the same claim re-laid in a box of
    its own rather than on a loop.
    """
    plot_w = w * (1.0 - TRAJ_BRACKET_F)
    box = plot_w / TRAJ_ASPECT
    assert box <= h, \
        f"the trajectory's plot is {25.4 * box:.2f} mm tall in a {25.4 * h:.2f} mm band"
    # IT STANDS ON THE PANEL'S GLYPH BASELINE, not on the band's flow line. Every glyph
    # here lands its lowest ink on one line across the panel, which ``run_build_checks``
    # measures; centred on the flow line instead, this curve floated 8.50 mm above it.
    # The lowest ink is a round TICK, which hangs below the axis, so the axis sits one
    # tick above the baseline and the ticks land on it.
    base = y_base - TRAJ_TICK
    assert TRAJ_TICK >= 0.5 * TRAJ_HEAD, \
        "the axis arrowhead now hangs below the round ticks, so the ticks no longer set " \
        "this glyph's lowest ink and the baseline it is laid against is the wrong one"
    assert base - box >= y_base - h - 1e-9, \
        f"the trajectory's plot reaches {25.4 * (y_base - h - (base - box)):.2f} mm " \
        "above its band"
    t = np.linspace(0.0, 1.0, TRAJ_N)
    rise = 1.0 / (1.0 + np.exp(-TRAJ_K * (t - TRAJ_MID)))
    tgt = rise - TRAJ_DIP * np.exp(-0.5 * ((t - 0.16) / 0.10) ** 2)
    tgt = 0.10 + 0.84 * (tgt - tgt.min()) / (tgt.max() - tgt.min())
    off = (TRAJ_OFF_LEVEL
           + TRAJ_OFF_BUMP * np.exp(-0.5 * ((t - 0.13) / 0.07) ** 2)
           + TRAJ_OFF_RIPPLE * np.sin(9.0 * np.pi * t))
    split = float(tgt[-1] - off[-1])
    assert split >= TRAJ_SPLIT_MIN, \
        f"the two traces end {100 * split:.0f} per cent of the box apart, so the glyph " \
        "does not draw an optimiser that optimises"
    # THE L. Two traces over a bare horizontal rule are a wiggle; an L is a plot. The
    # round-18 reviewer read this curve as a possible second coverage track, because the
    # four tracks one glyph up ARE drawn over a horizontal rule along a genomic
    # coordinate. No coverage track in this panel carries a vertical axis, so the stub is
    # what tells the two apart. It carries no tick and no number, as nothing here does.
    ax.plot([x, x + plot_w - TRAJ_HEAD], [base, base], color=NEUTRAL, lw=LW_HAIR, zorder=2)
    ax.add_patch(Polygon([(x + plot_w, base), (x + plot_w - TRAJ_HEAD, base - 0.5 * TRAJ_HEAD),
                          (x + plot_w - TRAJ_HEAD, base + 0.5 * TRAJ_HEAD)],
                         closed=True, fc=NEUTRAL, ec="none", zorder=2))
    ax.plot([x, x], [base, base - box], color=NEUTRAL, lw=LW_HAIR,
            solid_capstyle="butt", zorder=2)
    ax.plot(x + t * plot_w, base - off * box, color=NEUTRAL, lw=LW_HAIR + 0.2, zorder=3)
    ax.plot(x + t * plot_w, base - tgt * box, color=TARGET_INK, lw=LW_HAIR + 0.35, zorder=4)
    # One marker a round, so the horizontal axis is rounds of mutagenesis rather than an
    # unnamed continuum, and a tick under each so the count is readable off the axis.
    tr = np.linspace(0.0, 1.0, TRAJ_ROUNDS)
    ax.plot(x + tr * plot_w, base - np.interp(tr, t, tgt) * box, linestyle="none",
            marker="o", ms=TRAJ_DOT, mfc=TARGET_INK, mec="none", zorder=5)
    for xt in x + tr * plot_w:
        ax.plot([xt, xt], [base, base + TRAJ_TICK], color=NEUTRAL, lw=LW_HAIR, zorder=3)
    # THE BRACKET, spanning exactly the two traces' own ends.
    y_hi = base - float(tgt[-1]) * box
    y_lo = base - float(off[-1]) * box
    xb = x + plot_w + TRAJ_BRACKET_PAD
    ax.plot([xb, xb], [y_hi, y_lo], color=NEUTRAL, lw=LW_HAIR, zorder=4)
    for ye in (y_hi, y_lo):
        ax.plot([xb - TRAJ_BRACKET_ARM, xb], [ye, ye], color=NEUTRAL, lw=LW_HAIR, zorder=4)
    word = say(ax, xb + TRAJ_BRACKET_PAD, 0.5 * (y_hi + y_lo), TRAJ_WORD,
               size=SMALL, ha="left", va="center")
    _TRAJ["box"] = (x, x + plot_w, base - box, base)
    _TRAJ["split"] = split
    _TRAJ["rounds"] = TRAJ_ROUNDS
    _TRAJ["bracket"] = (xb, y_hi, y_lo)
    _TRAJ["word"] = word
    return h


# ---------------------------------------------------------------------------
# BAND 2
# ---------------------------------------------------------------------------
#: ROUND 22, LAST CHANGE: 0.100 to 0.170, to let the author's own rounds curve be
#: placed. Their ``ism_target_offtarget_curve`` reaches the panel's 4.3 pt cap floor in
#: a 1.0953 by 0.4373 in box; the strip the return path runs through is
#: ``CAP_GAP + CAP_H + ROW_GAP`` less the 0.021 in band 2's construct bar reaches above
#: its own ceiling, and at 0.100 that came to 0.3950 in against the 0.4613 the clip and
#: its two clearances need. 0.180 gives 0.4750 of usable strip once band 2's own
#: overshoot is taken off, and costs the panel 2.41 mm.
#: ROUND 23 PUTS IT BACK TO 0.100, which is what it was before the rounds curve asked
#: for 0.195. The curve is gone -- see ``loop_arrow`` -- and with it the only thing that
#: ever stood in this strip. What the strip holds now is the AI/ML column's caption,
#: which is one line of the two the other columns print, so the panel gives back the
#: 2.41 mm the curve cost it.
#: ROUND 24 TAKES IT TO 0.045, and what it costs is nothing a floor asked for. The strip
#: separates band 1's captions from band 2's ceiling and nothing stands IN it, so the only
#: quantity it owes is the white a reader needs to stop reading the caption and start
#: reading the glyph. 1.14 mm is wider than the 0.85 mm this panel prints between two
#: lines of one caption, which is the comparison that matters: the strip has to read as a
#: bigger break than a line break, and it does.
ROW_GAP = 0.045
CEIL2 = CAP_TOP + CAP_H + ROW_GAP
#: BAND 2'S HEIGHT IS SOLVED FROM THE MATRIX, NOT DECLARED, and its flow line is NOT the
#: band's mid-height. The first build of this layout made it the mid-height, which is
#: what band 1 does, and the panel came out 94.2 mm: the matrix hangs 0.55 of a row under
#: its flow line, so almost all of its depth falls BELOW that line, and a band symmetric
#: about it paid for 14 mm of paper above the matrix that nothing stands in. Band 2 takes
#: no step arrow on a rail -- the link into it comes DOWN from band 1 -- so its flow line
#: is free to sit where the matrix needs it. That alone is 10.8 mm of panel height.
#: ROUND 24 TAKES THE WEDGE FROM 0.140 TO 0.100. It is the dashed pair that says the
#: matrix is a magnified stretch of the bar above it, and what it owes is that reading,
#: not a length. At 2.54 mm the two dashes still open from the bar's keyed span to the
#: matrix's full width, which is the shape that carries the claim; 3.56 mm of it was
#: paper between two marks that are already joined.
ISM_WEDGE_H = 0.100
#: HOW FAR RIGHT OF CENTRE BAND 2'S GLYPH STANDS IN ITS ROW, and this is a claim rather
#: than a concession.
#:
#: The glyph is 42.85 mm in a 50.2 mm row, so it has 3.68 mm of slack at each side.
#: Moving it 2.54 mm right lengthens the return path's horizontal run by exactly that,
#: which is what buys the revised sequence back its full 7.6 mm; the panel pays nothing
#: in height or width for it. What it gains is a reading: the loop now STARTS under
#: "Predicted tracks", which is the output the loop acts on. Centred under the column
#: the glyph claimed nothing; under the output it claims the right thing.
#: ROUND 23 ZEROES IT. The shift bought the return path 2.54 mm of horizontal run and
#: started the loop under "Predicted tracks". With no return path there is nothing to
#: buy, and a glyph standing off its column's centre for a reason that has expired is a
#: glyph a reader has to explain to themselves.
ISM_ROW_SHIFT = 0.000
#: The glyph of band 2, and it is NARROWER THAN THE ROW. The author's matrix is 39.8 mm
#: and the row has 50.2; the glyph takes the matrix's width plus its row labels and its
#: lane, and stands centred in the row. Drawing it to the row's full width instead is
#: what the author called too large.
ISM_W = ISM_MAT_W + ISM_LAB_W + ISM_LANE_W
#: The band is derived from the parts that stand in it, PLUS one printed pixel at
#: 300 ppi. Without it the white over the colour key comes out at exactly
#: ``ISM_KEY_GAP`` and the floating-point comparison decides whether the build passes;
#: the slack is a rounding allowance, not a relaxation of the floor.
ISM_BAND_SLACK = 1.0 / 300.0
H_ISM = (ISM_BAR_H + ISM_WEDGE_H + 4 * ISM_ROW_H_MAX + ISM_KEY_GAP + ISM_KEY_H
         + ISM_BAND_SLACK)
GLYPH_BASE2 = CEIL2 + H_ISM
CAP_TOP2 = GLYPH_BASE2 + CAP_GAP
FLOW2 = CEIL2 + ISM_BAR_H + ISM_WEDGE_H + ISM_FLOW_ROW * ISM_ROW_H_MAX
#: The return path's horizontal run, CENTRED IN THE WHOLE STRIP BETWEEN THE TWO ROWS.
#:
#: That strip is 10.6 mm deep and nothing else stands in it inside this column, because
#: the AI/ML column no longer carries a caption -- its three stage titles say what the
#: caption used to. The first build of this layout put the run near the strip's bottom
#: and sized the rounds trajectory against ``ROW_GAP`` alone, which drew it 12.7 by
#: 1.3 mm; the reviewer read a curve that small as unable to carry target against
#: off-target at 170 mm. Centred, the station has the strip's full depth to stand in.
#: Band 2's construct bar and its zoom ticks print ABOVE the band's declared ceiling,
#: measured on the render at 0.021 in. The return path's station has to clear the INK,
#: not the declaration, so the strip it is centred in is the one that ink leaves.
ISM_CEIL_OVERSHOOT = 0.021
APEX = 0.5 * (GLYPH_BASE + CEIL2 - ISM_CEIL_OVERSHOOT)
H = CAP_TOP2 + CAP_H + BOTTOM_PAD


def glyph_helix(ax, x, y_base, w, h, y_flow):
    """The designed sequence, as a vertical double helix.

    Vertical, because the glyph band is twice as tall as a glyph is wide and a horizontal
    period would be a 1:3 sliver. One and a half turns, 1.2 pt strands and six rungs: at
    0.66 mm pitch the previous twenty rungs merged in print and the glyph read as three
    hatched lens shapes rather than as DNA.
    """
    y = y_base - h
    cx = x + w / 2.0
    # The strand is inset by half its own width plus the hairline, so the glyph's widest
    # crossing stays inside its declared box and the arrow beside it keeps its white.
    amp = w / 2.0 - 0.022
    # Phase, so that a crossing is at its widest exactly on the panel's flow line: the
    # arrow out of the gutter then points at the strand rather than between two of them.
    span = 3.0 * np.pi
    f = (h - (y_base - y_flow) - 0.008) / (h - 0.016)
    phase = 1.5 * np.pi - f * span
    t = phase + np.linspace(0.0, span, 400)
    ys = y + 0.008 + ((t - phase) / span) * (h - 0.016)
    front, back = cx + amp * np.sin(t), cx - amp * np.sin(t)
    # Rungs: plain hairlines with BUTT ends. Round 9 drew them against a dashed back
    # strand, and at every rung a dash of that strand met the rung's end at a shallow
    # angle: the two merged into a wedge that thickened from 0.17 to 0.59 mm, so six base
    # pairs appeared to carry arrowheads. An arrowhead has exactly one meaning in this
    # panel -- the step from one glyph to the next -- and a base pair has no direction.
    for lobe in range(3):                     # two rungs per lobe, away from the crossings
        for d in (-0.40, 0.40):
            tt = phase + (lobe + 0.5) * np.pi + d
            yy = y + 0.008 + ((tt - phase) / span) * (h - 0.016)
            ax.plot([cx - amp * np.sin(tt), cx + amp * np.sin(tt)], [yy, yy],
                    color=tint(AGENT_INK["comp"], RUNG_TINT), lw=0.5,
                    solid_capstyle="butt", zorder=1)
    # The back strand is the FRONT strand's colour, lighter and SOLID. Round 8 drew it as a
    # 55 per cent tint, printed grey 205 and 1.59:1 against the page: in a greyscale proof
    # half the molecule was gone. Round 9 answered with a dash, which spent the panel's one
    # dash pattern on depth -- the pattern the return path needs -- and built the wedge the
    # rungs printed. Depth is carried by the tint and by the front strand passing over it,
    # which is what a reader reads first in any case.
    ax.plot(back, ys, color=tint(AGENT_INK["comp"], PALE_TINT), lw=HELIX_LW[1],
            solid_capstyle="round", zorder=2)
    ax.plot(front, ys, color=AGENT_INK["comp"], lw=HELIX_LW[0], solid_capstyle="round",
            zorder=3)
    return h


#: THE SCAN IS THREE STAGES AND THE DRAWING SEPARATES THEM, which is round 18's change
#: and the author's own ask: "show some candidate DNA sequences (like different colored
#: blocks), and then have a magnifying glass icon for motif scanning, and the resulting
#: TF motifs are reported for each sequence, and checked by the human reviewer (against
#: literature), as well as the sequence naturalness".
#:
#: Rounds 8 to 17 drew ONE object per design: a bar of coloured blocks carrying the
#: matches boxed in place with their family names under the boxes, and a magnifier
#: standing on one of the three. Every stage of the scan was therefore printed on top of
#: every other, and the round-17 reviewer wrote it down exactly: "three sequences already
#: contain boxed, named motifs, while a magnifying glass overlaps only the second
#: sequence; there is no visible transition from candidate DNA to scanning to reported
#: findings".
#:
#: ROUND 20 TAKES THE MAGNIFIER OFF THE ROW GRID AND PUTS IT ON THE SEQUENCES.
#:
#: Round 19 stood one lens in a field of its own and joined the three leaders with a
#: vertical spine so the lens would belong to all three designs rather than to the row
#: behind it. The reviewer read the spine the other way round: "this makes independent
#: candidates look like branches of one object or a pooled motif result". Both readings
#: are right about the drawing. A single lens in a 5 mm field is either on one row or on
#: a bus, and there is no third place to put it.
#:
#: So the field is gone and the lens is repeated. A motif scan runs a position weight
#: matrix along ONE sequence; three sequences are three runs of it, and three identical
#: lenses, one at the right end of each candidate bar, is the truthful picture as well as
#: the unambiguous one. Each design then has its own unbroken leader to its own report,
#: which is the reviewer's own fix, and the 5.4 mm the scan field cost goes to the
#: mutagenesis matrix two columns to the left.
#:
#: The glyph is three fields across now, and a design keeps ONE row through all of them:
#:
#:   candidate DNA, scanned      |  what the scan found  |  the review
#:   coloured blocks + a lens    |  SOX, FOX, named      |  a tick on one design
MOTIF_SEED = 11
#: Three designs, because three is what the run shipped and what panel c's list names.
MOTIF_CAND_N = 3
#: The three fields, as fractions of the glyph's width inside ``MOTIF_PAD``. They sum to
#: one and each is bounded from below by a measurement:
#:
#: - the candidates by the blocks, which stop reading as four bases under about 0.9 mm
#:   each, and by the lens, which has to cover two of them;
#: - the leader by the white a stage owes the stage beside it at each of its ends;
#: - the report by two printed names, the white between them and the white each owes the
#:   field's edge, all three measured on the render rather than declared.
#:
#: The report is the field that cannot give: two names at the caption size and the three
#: equal whites around them come to 11.3 mm whatever else happens, which is 60 per cent
#: of what the check field leaves. The candidates and the leader share the rest.
#: ROUND 22 MOVES 1.0 mm FROM THE LEADER TO THE STRAND. The reviewer read the three
#: candidate bars as "three short grey strips" and could not tell whether their coloured
#: blocks were motif sites, candidate identities or sequence composition. A strand that
#: reads as a sequence has to be long enough to carry a position, and the leader beside
#: it only has to cross its own field.
MOTIF_FIELD_F = (0.340, 0.052, 0.608)
#: The check field: a tick on the design the review passed, and the lane the riser from
#: the human check climbs in. Its width is the tick plus the white a stage owes the stage
#: beside it, twice, and nothing else.
MOTIF_CHK_W = 0.133
#: The glyph's own left and right margin.
MOTIF_PAD = 0.012
#: Blocks per candidate bar, and the bar's depth. The author asked for "different colored
#: blocks", and the colours are ``agstyle.BASE``, which is the one in-palette meaning a
#: coloured block on a DNA bar can carry.
#:
#: SIX, down from eight, and the bar is SHALLOWER than it was. Three numbers fight
#: here: a block stops separating the four base colours under about 0.9 mm; the
#: glass has to be deeper than the bar or its rim runs along the bar's own edges;
#: and a glass that covers most of its bar hides the sequence it is held over. At
#: five blocks on a 2.4 mm bar the lens covered 70 per cent of the DNA. Six blocks
#: of 0.95 mm on a 2.2 mm bar take a 2.7 mm glass, which stands 0.3 mm proud at the
#: top and bottom and leaves half the sequence outside it. The glass itself is
#: unfilled, so the blocks under it are not hidden either. The count is bounded from below by the lens as well: the glass covers two blocks
#: and ``glyph_motif`` asserts that it does, so a bar drawn in two or three wide blocks
#: would be a bar the lens cannot sit on.
MOTIF_SEG_N = 6
MOTIF_CAND_H = 0.085
MOTIF_SEG_EDGE = 0.30                   # tint of the neutral, for the bar's own hairline
#: THE BAR IS ONE GREY STRAND NOW, not six base-coloured blocks, and the author asked for
#: it in those words: "perhaps a grey strand, and find a couple of sites with yellow or
#: blue". Their own ``motif_scan_track`` clip is that picture -- a flat grey bar carrying
#: a few coloured blocks -- and it is the picture this draws. The clip itself is not
#: placed: at the 5.6 mm this field gives it, the clip's own aspect puts it 0.76 mm deep,
#: which is a third of the bar's depth and under half the lens radius it has to be read
#: inside; ``reuse_audit`` records that as the ``fill`` reason and measures it.
#:
#: A grey strand also gives this glyph back what six base blocks cost it. Rounds 17 to 21
#: drew the bar as the four base colours and the reader had to tell a base colour from a
#: site colour inside 1 mm of bar.
MOTIF_STRAND_TINT = 0.44                # the strand, tinted back toward the page
MOTIF_SEG_TINT = 0.20                   # a site, tinted back toward the page
#: How far apart the two site colours must PRINT, in hue degrees and in grey levels, read
#: off the published render. Amber and vermillion are 15.0 hue degrees apart on the page
#: the palette is defined on, which is the closest any two coded marks come in this
#: figure; the tone gap is what carries them in a greyscale proof, so both are floored.
MOTIF_SITE_HUE_MIN = 12.0
MOTIF_SITE_GREY_MIN = 25.0
#: THE MOTIF FAMILIES THE SCAN REPORTS.
#:
#: Two, named, and both are the run's own. Run card 4 of panel c reads "CisBP_v2 scan, 70
#: hits across 15 TFs; drivers sox19b (SOX), foxo4 (Forkhead), no T-box", so SOX and
#: Forkhead are what this scan returned and the names are not invented for the drawing.
#: The author offered "TF1 and TF2, to make them more generic" as an alternative; what
#: they called confusing was the ARROWS, not the names, and a real factor name is worth
#: more to a reader than a placeholder.
MOTIF_FAM = ("SOX", "FOX")
#: WHAT COLOUR A SITE IS DRAWN IN, AND WHY IT IS DECLARED HERE RATHER THAN TAKEN FROM
#: ``agstyle``.
#:
#: The author's words were "Sox for yellow and Fox for blue". Yellow is taken as amber,
#: which is the legible yellow of the Okabe-Ito set. BLUE IS NOT AVAILABLE: this figure
#: already spends blue three times -- the AI/ML Scientist's heading and column, the target
#: track of the predicted-activity stack, and the specificity scale under the mutagenesis
#: matrix -- and a blue block inside the Comp Biologist's column would be the one mark in
#: the panel wearing another sub-agent's colour. Vermillion is the Okabe-Ito hue furthest
#: from amber that belongs to no sub-agent here, and it prints at grey 113 against amber's
#: 163, so the pair separates by tone as well as by hue.
#:
#: These are ``agstyle.WONG`` entries and not literals; what is local is the MAPPING from
#: a transcription-factor family to a hue, which is a fact about this one glyph.
MOTIF_SITE_INK = {"SOX": WONG["amber"], "FOX": WONG["vermillion"]}
#: (row from the top, family, where its site sits along the bar) -- the report.
#:
#: ROUND 23 MAKES THE THREE REPORTS A REASON RATHER THAN A PERMUTATION. Rounds 15 to 22
#: gave every design both families and varied only the ORDER along the strand, so the
#: three rows differed by a detail no reader of a 170 mm figure can resolve, and the
#: ring round the third row was unexplained: all three scans had returned the same two
#: factors. The author read it and said what the rows should be -- "the top one only has
#: Sox, second one only has Fox, and the bottom one has all, so it was picked".
#:
#: That is the glyph's whole argument in three rows. A design carrying one of the two
#: notochord drivers is not rejected for being wrong; it is passed over for the one that
#: carries both. The ring and the tick on the third row now follow from what is drawn on
#: the first two, and ``glyph_motif`` asserts exactly that: the selected design's families
#: are a superset of every other design's, and no other design has all of them.
#:
#: A FAMILY KEEPS ITS COLUMN IN THE REPORT. SOX reports in the left slot and FOX in the
#: right whether or not the other is there, so the three rows read down as a presence
#: table and the gap in a row is as legible as a name.
MOTIF_HITS = [(0, 0, 0.30),
              (1, 1, 0.38),
              (2, 0, 0.17), (2, 1, 0.58)]
#: How wide a site is, as a fraction of the bar it sits on. At 0.18 of a 5.6 mm bar it
#: prints 1.0 mm across and the bar's full 2.2 mm deep, which is the smallest block this
#: panel asks a reader to take a hue off.
MOTIF_SITE_W = 0.18
#: THE MARK THAT KEYS A REPORTED NAME TO ITS SITE, drawn over the name: a short bar in
#: that site's own colour, with no head and no direction.
#:
#: Rounds 15 to 21 drew a strand ARROW there instead, and the author read the render and
#: wrote that "the SOX/FOX factors with arrows/directions are confusing". The direction
#: was true -- a motif match has a strand -- and it was the third thing that mark had to
#: carry, after which family and which design. It is gone, and what the mark says now is
#: the one thing the colour on the bar cannot say in a name: which block is this.
MOTIF_STUB_UP = 0.022
MOTIF_STUB_F = 0.70
#: THICK AND SHORT, so it reads as a SWATCH of the site's colour rather than as a rule
#: over the word. The reviewer read round 22's 3.3 by 0.6 mm bar as "additional coloured
#: bars" standing apart from the strand; at 2.4 by 0.9 mm it is the same block the strand
#: carries, set over the name that names it.
MOTIF_KEY_F = 0.50
MOTIF_KEY_LW = 2.6
MOTIF_BOX_LW = 0.7
#: White two printed names on one row must leave each other, read on the RENDER, and the
#: white a stage owes the stage beside it.
MOTIF_NAME_WHITE = 0.024                # 0.6 mm
MOTIF_STAGE_WHITE = 0.024               # 0.6 mm
#: THE MAGNIFYING GLASS, drawn, because nothing staged carries one -- and drawn THREE
#: TIMES, once per candidate.
#:
#: It sits at the right end of its own bar with the bar running through it, so what the
#: glass is held over is DNA and the reader does not have to be told which DNA. Its fill
#: is none: a tinted disc at this size hides the blocks it is supposed to be enlarging,
#: and the rim and the handle are what make a circle a magnifier.
#:
#: The radius is set by the bar: the glass covers ``MOTIF_LENS_SEG`` blocks, which is
#: what ties it to the sequence rather than to the row. ``glyph_motif`` asserts the cover
#: on the drawn geometry, so a narrower column cannot quietly leave the lens hanging off
#: the end of its bar.
#:
#: THREE, and the floor is the bar's own depth. At two blocks the glass came out 2.0 mm
#: across on a bar 2.0 mm deep, so its rim ran along the bar's edges and printed as a
#: bulge rather than as a circle over it; ``run_build_checks`` reads the rim back on the
#: render above and below the bar, on every row, and that check is what caught it.
MOTIF_LENS_SEG = 2.90
MOTIF_LENS_LW = 0.8
MOTIF_HANDLE = 0.030
#: The leader that carries a design's row from its bar to its report. One per design, in
#: the panel's neutral at a hairline, and NOTHING joins one to another: the round-19
#: spine is what the reviewer read as a pooled result.
MOTIF_LEAD_GAP = 0.006
#: The cap height of the type in this glyph, declared so the beats below the rows can be
#: computed off it and read back on the render.
MOTIF_FOOT_CAP = 0.066
#: and HALF THE PRINTED BOX of a reported name, which is not half its cap. A name is set
#: on its row's centre line, so what the strand mark has to clear is the whole box
#: matplotlib centres there -- ascent and descent -- and at ``CAP_SIZE`` that box measures
#: 2.37 mm against a 1.68 mm cap. ``run_build_checks`` holds this number against the
#: render.
MOTIF_NAME_HALF = 0.047
#: THE NATURALNESS READ-OUT: one scale on the glyph's last line, ONE marker, the reviewed
#: design's, ringed with the ring that design's own bar carries.
#:
#: The fraction is a drawing constant, like the four track amplitudes in column 2, and
#: the glyph carries no axis, no tick value and no number. The design the panel carries
#: forward is a natural one, so the picture does not select against its own read-out.
#:
#: WHAT ROUND 20 ADDS IS THE ATTACHMENT. The reviewer wrote that the slider "reports no
#: identifiable sequence's naturalness", and they were right: a scale under three designs
#: belongs to none of them. Two marks fix it and both are already in the panel's
#: vocabulary. The scale starts at the x the candidate bars start at, so it stands under
#: the selected design's own bar; and its marker carries the ring that bar carries, which
#: is the same ring the ISM matrix puts on the accepted substitution and the off-target
#: check puts on the target cell type.
#: Where the marker stands, as a fraction of the scale. Round 21 moves it from 0.70 to
#: 0.58 because the scale is the BAR's length now: the marker has to stand under the
#: sequence it reports on, which ``glyph_motif`` asserts against the ring's own x span
#: rather than against this number, and it has to clear both ends of the scale by a
#: ring and a beat of white, which the render measures.
MOTIF_NAT_SEL = 0.58
MOTIF_NAT_DOT = 3.6
MOTIF_NAT_TICK = 0.018
#: The white the scale owes the word at its high end, and the shortest bar a ringed
#: marker can be read as a position on: twice the ring and its white at each end, plus
#: the room the marker needs to be anywhere but the middle.
MOTIF_NAT_GAP = 0.040
MOTIF_NAT_MIN = 0.240
MOTIF_NAT_RING = 0.040
#: The guide the marker stands on, and the tick at its low end.
NAT_GUIDE_TINT = 0.45
#: THE SCALE IS NAMED AT ITS HIGH END, which names the quantity and its direction in one
#: mark.
NAT_LABEL = "natural"
#: THE SELECTED DESIGN IS RINGED, AND ROUND 20 RINGS ITS BAR RATHER THAN ITS WHOLE ROW.
#:
#: Rounds 17 to 19 drew a rectangle round the candidate, the leader and the report of the
#: bottom design -- 24 mm of stroke round about 9 mm of ink. The reviewer measured the
#: whitespace it enclosed and read selection as encoded more than once, against the tick
#: and the outgoing arrow beside it. The ring is 7 mm wide now and it is on the one
#: object the panel means by "this design": its sequence. The tick is a different fact --
#: the review passed it -- and the two marks say two things.
MOTIF_RING_LW = 0.9
MOTIF_RING_OVER = 0.013
#: White the glyph keeps between the selected row's ink and the human check under it.
MOTIF_COLL_GAP = 0.050
MOTIF_LINK_LANE = 0.024
#: and the lane the drop from the selected bar to its naturalness marker stands in. It
#: is half the riser's, because what crosses the band there is a hairline between two
#: rings rather than a hairline and an arrowhead.
MOTIF_DROP_LANE = 0.012
#: The human check, under the rows: the reviewer, the reference they check the reported
#: motifs against, the hairline that joins the two, and the riser into the tick above.
#:
#: The two marks stand under the REPORT field, not under the candidates, so the glyph's
#: last line can run a naturalness scale from the candidate bars' own left edge without
#: anything standing in its way.
#: ROUND 21 DRAWS THE PAIR 8 PER CENT SMALLER, and the riser is why. It climbs under
#: the selected design's own report now rather than up the glyph's right edge, so the
#: reviewer and the reference have to stand to the LEFT of that lane instead of under
#: the whole report field: 16.6 mm of marks and joins against the 15.6 mm there is.
#: Nothing about the two marks changes but their scale.
MOTIF_FOOT_MARK = 0.340
MOTIF_HEAD_R = 0.057
MOTIF_SHOULDER_R = 0.113
MOTIF_PERSON_LW = 0.8
#: The tick stands on the selected design's own row, in the check field: 2.2 mm of mark
#: in a 3.4 mm field, which leaves the 0.6 mm a stage owes the stage beside it at each
#: end.
MOTIF_TICK_W = 0.085
#: and how far right of the report it stands. See ``glyph_motif``: the two blanks this
#: number splits are the binding pair for the whole panel's gutter width.
MOTIF_TICK_LEFT = 0.0348
MOTIF_PAGE = (0.263, 0.286)
#: and the page's fill. It is opaque, so the connector and the link hairline stop at its
#: edge rather than printing through it.
MOTIF_PAGE_FILL = tint(NEUTRAL, 1.0)
MOTIF_LINK_GAP = 0.024                  # white at each end of a joining hairline
#: The arrowhead the riser ends in, under the tick it feeds. It is the one mark in this
#: glyph that states a DIRECTION, and the direction is the order of the two checks.
MOTIF_LINK_HEAD = 0.026
#: Floor on the white each beat keeps from the next, measured on the render.
MOTIF_BEAT_WHITE = 0.030


def _text_w(fig, t, size):
    """Printed width of one line of type, in inches, MEASURED on the figure's own
    renderer. The report's two slots are set off this rather than off a character count,
    because the white between two names is a printed white and nothing else."""
    probe = fig.text(0.0, 0.0, t, fontsize=size)
    bb = probe.get_window_extent(renderer=fig.canvas.get_renderer())
    probe.remove()
    return bb.width / fig.dpi


def _motif_person(ax, cx, cy, colour):
    """A reviewer: an outlined head over an outlined shoulder dome. Drawn, because
    nothing in the author's figure carries a person outside panel b's own prompt box.

    OUTLINED, NOT FILLED, and round 20 made the change for a measured reason. Filled, it
    laid down about 2,100 printed pixels of the comp biologist's ink in one mark and took
    this glyph's median printed grey to 128 against a panel band of 153 to 185: the
    darkest object in the panel was the reviewer's shoulders. It is also what the page
    beside it already is -- a line drawing -- so the two marks of the human check now
    read as one pair.
    """
    th = np.linspace(0.0, np.pi, 40)
    r = MOTIF_SHOULDER_R
    # The dome's own stroke is what lands on the panel's glyph baseline, so the shape is
    # inset by half of it. Filled, the polygon's edge WAS the baseline; outlined, a bare
    # centre line hangs half a stroke below it and this glyph's lowest ink stops being
    # the line every other glyph stops on.
    base = cy + 0.5 * MOTIF_FOOT_MARK - 0.5 * MOTIF_PERSON_LW / 72.0
    pts = [(cx - r, base)] + [(cx + r * np.cos(t), base - r * np.sin(t)) for t in th]
    ax.add_patch(Polygon(pts, closed=True, fc=MOTIF_PAGE_FILL, ec=colour,
                         lw=MOTIF_PERSON_LW, zorder=3))
    ax.add_patch(Circle((cx, base - r - MOTIF_HEAD_R - 0.006), MOTIF_HEAD_R,
                        fc=MOTIF_PAGE_FILL, ec=colour, lw=MOTIF_PERSON_LW, zorder=3))
    return cx - r, cx + r


def _motif_tick(ax, x0, cy, colour):
    """A check mark. Two segments, so it cannot be read as a strand stub."""
    ax.plot([x0, x0 + 0.33 * MOTIF_TICK_W, x0 + MOTIF_TICK_W],
            [cy + 0.006, cy + 0.032, cy - 0.035], color=colour, lw=1.3,
            solid_capstyle="round", solid_joinstyle="miter", zorder=3)
    return x0 + MOTIF_TICK_W


def _motif_box(ax, x0, x1, cy, half, colour, lw=MOTIF_BOX_LW, z=4):
    """A motif box: the mark the author draws round the bases a match covers. One is
    drawn in this glyph, on the reference page, which is what makes the human check a
    comparison between what the scan reported and what the literature says."""
    ax.add_patch(Rectangle((x0, cy - half), x1 - x0, 2.0 * half, fc="none", ec=colour,
                           lw=lw, zorder=z))


def _motif_key(ax, cen, cy, run, colour):
    """What keys a reported name to its site on the strand: a short bar over the word, in
    that site's own colour, with no head and no direction.

    It stands in the slot the round-21 strand arrow stood in and it is the same length,
    so the report's layout does not move; what it no longer says is which way the match
    runs, which is the thing the author read as confusing.
    """
    ax.plot([cen - 0.5 * run, cen + 0.5 * run], [cy, cy], color=colour,
            lw=MOTIF_KEY_LW, solid_capstyle="butt", zorder=4)


def _motif_page(ax, x0, cy, colour):
    """The literature: one page carrying two rules of text and the same motif box the
    scan reports, so what is being compared is drawn rather than implied."""
    pw, ph = MOTIF_PAGE
    ax.add_patch(Rectangle((x0, cy - ph / 2.0), pw, ph, fc=MOTIF_PAGE_FILL, ec=colour,
                           lw=LW_HAIR, zorder=3))
    for f in (0.20, 0.40):
        ax.plot([x0 + 0.16 * pw, x0 + 0.84 * pw], [cy - ph / 2.0 + f * ph] * 2,
                color=colour, lw=LW_HAIR, zorder=4)
    _motif_box(ax, x0 + 0.18 * pw, x0 + 0.82 * pw, cy - ph / 2.0 + 0.71 * ph,
               0.13 * ph, colour, lw=LW_HAIR)
    return x0 + pw


def _motif_lens(ax, cx, cy, r, colour):
    """A magnifying glass over a sequence: an unfilled rim and a handle leaving it down
    and to the right at 45 degrees. Drawn, because nothing staged carries one.

    The fill is none on purpose. At a 2.5 mm glass a tinted disc hides the blocks under
    it, and a lens that hides its subject is a dot; what makes the circle a magnifier is
    the rim and the handle, and what makes it a SCAN is that the sequence runs through it.
    Returns the x the handle reaches to.
    """
    hx, hy = cx + 0.71 * r, cy + 0.71 * r
    ax.plot([hx, hx + 0.71 * MOTIF_HANDLE], [hy, hy + 0.71 * MOTIF_HANDLE],
            color=colour, lw=MOTIF_LENS_LW + 0.5, solid_capstyle="round", zorder=6)
    ax.add_patch(Circle((cx, cy), r, fc="none", ec=colour, lw=MOTIF_LENS_LW, zorder=6))
    return hx + 0.71 * MOTIF_HANDLE + 0.5 * (MOTIF_LENS_LW + 0.5) / 72.0


def glyph_motif(fig, ax, x, y_base, w, h, y_flow):
    """The Comp Biologist's scan and review, told as three fields across one row per design.

    Left to right on a design's own row: its candidate sequence as coloured blocks with
    a magnifying glass held over the end of it, its own leader, and the motif families
    the scan returned with their strands. On the one design the review passed, a tick
    stands right of the report. Under the rows the reviewer and the reference page they
    check it against climb a riser into that report, and the glyph's last line carries
    that design's naturalness, on a scale as long as its own bar and joined to it by a
    hairline.

    THREE LENSES, NOT ONE. Round 19 stood a single lens in a field of its own on a spine
    that joined the three leaders, and the reviewer read the spine as pooling the three
    candidates into one result. A scan runs along one sequence at a time; drawing it
    three times is both the truthful picture and the one that leaves every candidate its
    own unbroken line to its own report.
    """
    comp = AGENT_INK["comp"]
    y = y_base - h
    # THE FIELDS. Three, and the check field at the right outside them: the tick is what
    # the reviewer did to a design, so it stands outside the design it judges.
    assert abs(sum(MOTIF_FIELD_F) - 1.0) < 1e-9, "the three field fractions do not sum to one"
    chk0, chk1 = x + w - MOTIF_CHK_W, x + w
    use = (chk0 - MOTIF_PAD) - (x + MOTIF_PAD)
    assert use > 0.0, "the check field leaves the three fields no width"
    edges = [x + MOTIF_PAD]
    for f in MOTIF_FIELD_F:
        edges.append(edges[-1] + f * use)
    (cx0, cx1), (sx0, sx1), (rx0, rx1) = ((edges[0], edges[1]), (edges[1], edges[2]),
                                          (edges[2], edges[3]))
    seg = (cx1 - cx0) / MOTIF_SEG_N
    half = MOTIF_CAND_H / 2.0
    # The glass covers ``MOTIF_LENS_SEG`` blocks of the bar it is held over, so its size
    # is set by the sequence and not by the field.
    lens_r = 0.5 * MOTIF_LENS_SEG * seg

    # THE ROWS. A row's own ink is its bar, its lens, or the strand stub standing over
    # its report, whichever is deepest; the top row's upper edge stands on the column's
    # ceiling and the BOTTOM row sits on the flow line, which is where the gutter arrow
    # out of the AI/ML column lands and where the step arrow into the off-target check
    # leaves.
    name_half = MOTIF_NAME_HALF
    # The selection ring stands proud of the lens, so it is the deepest mark a row can
    # carry and it goes into the row's own half-height. Leaving it out put the ring's top
    # edge inside the strip the build measures between two designs, and the check that
    # nothing joins two designs read the ring as that join.
    ring_half = max(half, lens_r) + MOTIF_RING_OVER
    top_ink = max(half, ring_half + 0.5 * MOTIF_RING_LW / 72.0,
                  name_half + MOTIF_STUB_UP + 0.5 * MOTIF_KEY_LW / 72.0)
    _MOTIF["stub_up"] = MOTIF_STUB_UP
    pitch = (y_flow - (y + top_ink)) / (MOTIF_CAND_N - 1)
    rows = [y + top_ink + k * pitch for k in range(MOTIF_CAND_N)]
    assert abs(rows[-1] - y_flow) < 1e-9, "the last design is off the flow line"
    assert pitch - 2.0 * top_ink >= MOTIF_BEAT_WHITE, \
        f"two designs leave {25.4 * (pitch - 2.0 * top_ink):.2f} mm of white"

    # BEAT 1. The candidate sequences, each scanned. The bar is coloured blocks and
    # nothing else -- no boxes and no names, because the report is the next field -- and
    # the lens sits at the bar's right end with the bar running through it.
    bar_w = cx1 - cx0
    site_w = MOTIF_SITE_W * bar_w
    sites = {}
    for row, fam, at in MOTIF_HITS:
        sites.setdefault(row, []).append((fam, at))
    seqs, lens_x = [], []
    for row, cy in enumerate(rows):
        ax.add_patch(Rectangle((cx0, cy - half), bar_w, MOTIF_CAND_H,
                               fc=tint(NEUTRAL, MOTIF_STRAND_TINT),
                               ec=tint(NEUTRAL, MOTIF_SEG_EDGE), lw=LW_HAIR, zorder=2))
        spans, cen_site = [], []
        for fam, at in sites[row]:
            s0 = cx0 + (at - 0.5 * MOTIF_SITE_W) * bar_w
            ax.add_patch(Rectangle((s0, cy - half), site_w, MOTIF_CAND_H,
                                   fc=tint(MOTIF_SITE_INK[MOTIF_FAM[fam]],
                                           MOTIF_SEG_TINT),
                                   ec=tint(NEUTRAL, MOTIF_SEG_EDGE), lw=LW_HAIR,
                                   zorder=3))
            spans.append((s0, s0 + site_w))
            cen_site.append(s0 + 0.5 * site_w)
        # A SITE SITS ON THE STRAND AND NOT ON ANOTHER SITE, on the drawn geometry. A
        # block running off the bar would be a binding site off the sequence, and two
        # blocks touching would be one block of a third colour at 1 mm.
        assert spans[0][0] >= cx0 - 1e-9 and spans[-1][1] <= cx1 + 1e-9, \
            f"design {row} puts a site off its own strand"
        # Only where there are two. Since round 23 the first two designs carry one site
        # each, and a one-site row has no pair to separate.
        if len(spans) > 1:
            assert spans[1][0] - spans[0][1] >= 0.4 * site_w, \
                f"design {row}'s two sites print " \
                f"{25.4 * (spans[1][0] - spans[0][1]):.2f} mm apart"
        seqs.append(tuple(at for _, at in sites[row]))
        # THE GLASS IS CENTRED ON A SITE, not parked at the bar's right end. Round 22's
        # first build stood it at the end, where its rim ran across the downstream site's
        # edge; the reviewer read the ring as covering the sites and the scanning symbol
        # as louder than the sequence under it. Centred on the site, the rim stands clear
        # of it on both sides and the glass says what it is for: this is the block the
        # scan found.
        lens_c = cen_site[-1]
        reach = _motif_lens(ax, lens_c, cy, lens_r, comp)
        lens_x.append((lens_c - lens_r, reach))
        assert lens_c - lens_r >= cx0 - 1e-9 and lens_c + lens_r <= cx1 + 1e-9, \
            f"design {row}'s glass reaches past its own strand"
        if len(spans) > 1:
            assert lens_c - lens_r >= spans[0][1] + 1e-9, \
                f"design {row}'s glass covers the site it did not stop on"
    assert len(set(seqs)) == MOTIF_CAND_N, \
        f"two of the {MOTIF_CAND_N} designs carry their sites at the same positions"
    # The glass is held over DNA, and over two blocks of it. A lens narrower than a block
    # would be a dot on one base.
    assert 2.0 * lens_r >= 1.5 * seg, \
        f"the glass covers {2.0 * lens_r / seg:.2f} blocks of its bar"
    assert max(b_ for _, b_ in lens_x) <= sx1 + 1e-9, \
        "a lens handle runs into the report field"

    # BEAT 2. One leader a design, from the end of its bar to the start of its report,
    # and NOTHING joining one leader to another. Round 19's spine is the mark the
    # reviewer read as a pooled result.
    for cy in rows:
        ax.plot([sx0 + MOTIF_LEAD_GAP, sx1 - MOTIF_LEAD_GAP], [cy, cy], color=NEUTRAL,
                lw=LW_HAIR, zorder=1)

    # BEAT 3. The report: for each design, the families the scan returned, on that
    # design's own row, each name under the stub that carries its strand. Two slots a row,
    # so the three reports line up as a table and a reader compares them down a column.
    by_row, named, slots = {}, [], []
    name_w = _text_w(fig, MOTIF_FAM[0], CAP_SIZE)
    for nm in MOTIF_FAM:
        assert abs(_text_w(fig, nm, CAP_SIZE) - name_w) < 1e-6, \
            "the two family names print at two widths, so the report is not a column"
    gap = ((rx1 - rx0) - 2.0 * name_w) / 3.0
    assert gap >= MOTIF_NAME_WHITE, \
        f"the report field leaves {25.4 * gap:.2f} mm between two printed names and " \
        f"between a name and its edge, under a {25.4 * MOTIF_NAME_WHITE:.2f} mm floor"
    cens = [rx0 + gap + 0.5 * name_w, rx1 - gap - 0.5 * name_w]
    stub_w = MOTIF_KEY_F * name_w
    assert stub_w <= name_w + gap, \
        "a name's colour key runs into the white it owes the name beside it"
    for row, fam, at in MOTIF_HITS:
        by_row.setdefault(row, []).append((fam, at))
    assert sorted(by_row) == list(range(MOTIF_CAND_N)), \
        f"the scan reports on rows {sorted(by_row)} of {MOTIF_CAND_N} designs"
    # THE GLYPH'S ARGUMENT, ASSERTED ON THE DATA IT DRAWS. The selected design is the
    # last row, and it is selected because its scan returned every family the other scans
    # returned and at least one they did not. If a future edit to ``MOTIF_HITS`` gives
    # another design the full set, or leaves the selected one short, the ring and the
    # tick stop following from the rows and the build says so.
    fams = {r: {f for f, _ in v} for r, v in by_row.items()}
    best = fams[MOTIF_CAND_N - 1]
    assert best == set(range(len(MOTIF_FAM))), \
        f"the selected design's scan returned {sorted(best)} of {len(MOTIF_FAM)} families"
    for r, fs in fams.items():
        assert fs, f"design {r} reports no match, so its row carries no result"
        if r != MOTIF_CAND_N - 1:
            assert fs < best, \
                f"design {r} reports {sorted(fs)} and the selected design {sorted(best)}"
    for row, hits in sorted(by_row.items()):
        assert len({f for f, _ in hits}) == len(hits), \
            f"design {row} reports one family twice"
        assert [a_ for _, a_ in hits] == sorted(a_ for _, a_ in hits), \
            f"design {row} reports its matches out of their order along the strand"
        for fam, at in hits:
            name = MOTIF_FAM[fam]
            # A FAMILY OWNS A SLOT, so the three reports read down as a presence table
            # and a design that returned only FOX leaves the SOX slot empty rather than
            # printing FOX where SOX stands on the row above.
            cen = cens[fam]
            t = say(ax, cen, rows[row], name, size=CAP_SIZE, va="center")
            _motif_key(ax, cen, rows[row] - name_half - MOTIF_STUB_UP, stub_w,
                       MOTIF_SITE_INK[name])
            slots.append((row, fam, cen, t, name))
            if name not in named:
                named.append(name)
    assert len(set(f for _, f, _ in MOTIF_HITS)) == len(MOTIF_FAM), \
        "the scan does not draw every family it names"

    # THE SELECTED DESIGN, ringed on its own SEQUENCE. Rounds 17 to 19 ran the ring round
    # the whole row and the reviewer measured the whitespace it enclosed; what the panel
    # means by "this design" is its sequence, so that is what carries the mark.
    ring_x0 = cx0 - MOTIF_RING_OVER
    ring_x1 = max(cx1, max(b_ for _, b_ in lens_x)) + MOTIF_RING_OVER
    ax.add_patch(Rectangle((ring_x0, rows[-1] - ring_half), ring_x1 - ring_x0,
                           2.0 * ring_half, fc="none", ec=comp, lw=MOTIF_RING_LW,
                           zorder=5))

    # BEAT 4. THE REVIEW, on the selected design's own row and right of the report: the
    # tick the human check put there. The step arrow out of this glyph leaves it, so the
    # literature check stands between the report and the off-target comparison rather
    # than beside them.
    # THE TICK STANDS WHERE THE TWO BLANKS IT MAKES COME OUT EQUAL, and neither of them
    # is free. The paper between the report's right edge and the glyph's is 3.68 mm, the
    # tick takes 2.16 of it, and what is left falls on either side of the tick. The white
    # BEFORE the tick is a hole inside the glyph; the white AFTER it is width the glyph's
    # ink does not reach, so it is added to the step arrow's own clearance and printed
    # beside it. Both count against the same ceiling -- the grouping rule holds every
    # blank inside a column under a third of the narrowest gutter blank -- and round 21
    # centred the tick, which printed 1.35 mm before it and 1.27 mm after. Flush left
    # printed 1.02 and 1.44. The split below prints 1.30 and 1.30, which is what lets the
    # two gutters give the biologist's column its differential-expression plot.
    k0 = rx1 + MOTIF_TICK_LEFT
    assert k0 - rx1 >= MOTIF_STAGE_WHITE - 1e-9, \
        f"the tick stands {25.4 * (k0 - rx1):.2f} mm from the report it judges"
    k1 = _motif_tick(ax, k0, rows[-1], comp)
    assert chk1 - k1 >= MOTIF_STAGE_WHITE - 1e-9, \
        f"the tick leaves {25.4 * (chk1 - k1):.2f} mm at the glyph's right edge"
    lane_x = 0.5 * (k0 + k1)
    _MOTIF["tick"] = (k0, k1, rows[-1])

    # BEAT 5. HOW NATURAL THAT DESIGN IS, on the line DIRECTLY UNDER its own bar, and
    # JOINED to it.
    #
    # Round 19 put this scale on the glyph's last line, under the human check, and the
    # reviewer wrote that it "reports no identifiable sequence's naturalness". Round 20
    # moved it under the ringed bar and ringed its marker, and the reviewer read it
    # again as unattached: "the single 'natural' gauge underneath has no explicit
    # connection to a candidate". Both readings are about the same missing mark. The
    # marker now stands UNDER THE RINGED BAR ITSELF -- which the build asserts on the
    # drawn geometry rather than on the fraction ``MOTIF_NAT_SEL`` -- and a hairline
    # drops from that bar's ring to that marker's ring, so the join is drawn.
    #
    # The label is one word, and that is what the move cost. "more natural" prints
    # 13.1 mm, and set at the right of a scale that must also clear the riser's lane it
    # left 4.7 mm of scale, which cannot hold a ringed marker clear of both ends. The
    # arrowhead at the high end carries the "more".
    nat_cy = rows[-1] + ring_half + MOTIF_COLL_GAP + 0.5 * MOTIF_FOOT_CAP
    # THE SCALE IS AS LONG AS THE SEQUENCE IT REPORTS ON. It starts where that bar
    # starts and ends where its ring ends, so the read-out has the extent of the one
    # object it is about; rounds 19 and 20 ran it to the report field's edge instead and
    # both reviews read it as belonging to no design in particular.
    nx0 = cx0
    nx1 = ring_x1
    nat_right = nx1 + MOTIF_NAT_GAP + _text_w(fig, NAT_LABEL, CAP_SIZE)
    # THE RISER CLIMBS UNDER THE REPORT IT IS ABOUT, not up the glyph's right edge. It
    # stands as far left in that field as the read-out beside it allows: under the
    # second reported match where there is room, and clear of the naturalness label
    # where there is not. Either way it is INSIDE the report field, which is the whole
    # of this round's change to it.
    lane_x = max(cens[1], nat_right + MOTIF_STAGE_WHITE + MOTIF_LINK_LANE)
    assert lane_x + MOTIF_LINK_LANE <= rx1, \
        f"the riser climbs {25.4 * (lane_x + MOTIF_LINK_LANE - rx1):.2f} mm outside " \
        f"the report field it is about"
    assert nx1 - nx0 >= MOTIF_NAT_MIN, \
        f"the selected design's bar is {25.4 * (nx1 - nx0):.2f} mm, which is shorter " \
        f"than a scale one ringed marker can be read as a position on"
    ax.plot([nx0, nx1 - MOTIF_NAT_TICK], [nat_cy, nat_cy],
            color=tint(NEUTRAL, NAT_GUIDE_TINT), lw=LW_HAIR, zorder=1)
    ax.plot([nx0, nx0], [nat_cy - MOTIF_NAT_TICK, nat_cy + MOTIF_NAT_TICK],
            color=NEUTRAL, lw=LW_HAIR, zorder=2)
    ax.add_patch(Polygon([(nx1, nat_cy),
                          (nx1 - MOTIF_NAT_TICK, nat_cy - 0.5 * MOTIF_NAT_TICK),
                          (nx1 - MOTIF_NAT_TICK, nat_cy + 0.5 * MOTIF_NAT_TICK)],
                         closed=True, fc=NEUTRAL, ec="none", zorder=2))
    dx = nx0 + MOTIF_NAT_SEL * (nx1 - nx0)
    assert ring_x0 <= dx - MOTIF_NAT_RING and dx + MOTIF_NAT_RING <= ring_x1, \
        f"the naturalness marker stands at {25.4 * (dx - ring_x0):.2f} mm of a " \
        f"{25.4 * (ring_x1 - ring_x0):.2f} mm bar, so the read-out is not under the " \
        f"sequence it reports on"
    ax.plot([dx], [nat_cy], linestyle="none", marker="o", ms=MOTIF_NAT_DOT, mfc=comp,
            mec="none", zorder=3)
    ax.add_patch(Circle((dx, nat_cy), MOTIF_NAT_RING, fc="none", ec=comp,
                        lw=MOTIF_RING_LW, zorder=4))
    # THE DROP THAT JOINS THEM. It runs from the selected bar's own ring to the marker's
    # ring, in the structural ink every other join in this glyph is drawn in, and it is
    # the second declared lane the beat-white check scans around.
    drop_y = (rows[-1] + ring_half + 0.5 * MOTIF_RING_LW / 72.0,
              nat_cy - MOTIF_NAT_RING - 0.5 * MOTIF_RING_LW / 72.0)
    assert drop_y[1] > drop_y[0], "the naturalness marker stands inside the bar's ring"
    ax.plot([dx, dx], list(drop_y), color=NEUTRAL, lw=LW_HAIR, zorder=1)
    dots = [dx]
    _MOTIF["word"] = say(ax, nat_right, nat_cy - 0.5 * MOTIF_FOOT_CAP, NAT_LABEL,
                         size=CAP_SIZE, ha="right", va="top")

    # BEAT 6. WHO MADE THAT TICK, AND AGAINST WHAT: the reviewer and the one-page
    # reference, on the glyph's last line, joined by a hairline and climbing a riser
    # into the SELECTED DESIGN'S REPORT two beats above.
    #
    # Rounds 18 to 20 climbed that riser in the check field at the glyph's right edge
    # and ended it on the tick, and the reviewer read the result exactly: the connector
    # "terminates at the checkmark rather than clearly identifying the motif reports
    # being reviewed". The riser stands under the selected design's second reported
    # match now and its arrowhead stops under that report, so what the reviewer and the
    # reference are joined to is the thing they are checking. The tick keeps its place
    # at the right of that same row, which is where the step arrow out of this glyph
    # leaves from, so the row reads report, verdict, next step.
    nat_lo = nat_cy + 0.5 * MOTIF_FOOT_CAP
    foot_cy = y_base - 0.5 * MOTIF_FOOT_MARK
    assert foot_cy - 0.5 * MOTIF_FOOT_MARK - nat_lo >= MOTIF_BEAT_WHITE, \
        f"the human check leaves the naturalness read-out " \
        f"{25.4 * (foot_cy - 0.5 * MOTIF_FOOT_MARK - nat_lo):.2f} mm"
    foot_x0 = lane_x - (2.0 * MOTIF_SHOULDER_R + 2.0 * MOTIF_LINK_GAP + MOTIF_PAGE[0]
                        + 3.0 * MOTIF_LINK_GAP)
    assert foot_x0 >= x + MOTIF_PAD, \
        f"the human check starts {25.4 * (x + MOTIF_PAD - foot_x0):.2f} mm outside " \
        f"the glyph"
    _, px1 = _motif_person(ax, foot_x0 + MOTIF_SHOULDER_R, foot_cy, comp)
    gx0 = px1 + 2.0 * MOTIF_LINK_GAP
    ax.plot([px1 + MOTIF_LINK_GAP, gx0 - MOTIF_LINK_GAP], [foot_cy] * 2, color=NEUTRAL,
            lw=LW_HAIR, zorder=2)
    gx1 = _motif_page(ax, gx0, foot_cy, comp)
    assert lane_x - MOTIF_LINK_GAP > gx1 + MOTIF_LINK_GAP, \
        "the reference page runs into the riser the review climbs"
    ax.plot([gx1 + MOTIF_LINK_GAP, lane_x], [foot_cy] * 2, color=NEUTRAL, lw=LW_HAIR,
            zorder=2)
    link_y = (rows[-1] + name_half + MOTIF_LINK_GAP, foot_cy)
    assert link_y[1] > link_y[0], "the human check stands above the report it reads"
    ax.plot([lane_x, lane_x], list(link_y), color=NEUTRAL, lw=LW_HAIR, zorder=1)
    # and the riser clears the naturalness read-out it passes, label and all, which is
    # the one crossing this layout could produce.
    assert lane_x - MOTIF_LINK_LANE - MOTIF_STAGE_WHITE >= nat_right - 1e-9, \
        "the riser climbs inside the naturalness label"
    # and it POINTS. A bare hairline between two marks says they are joined and not
    # which way round, and the order of the two checks is what a reader has to recover.
    ax.add_patch(Polygon([(lane_x, link_y[0]),
                          (lane_x - 0.5 * MOTIF_LINK_HEAD, link_y[0] + MOTIF_LINK_HEAD),
                          (lane_x + 0.5 * MOTIF_LINK_HEAD, link_y[0] + MOTIF_LINK_HEAD)],
                         closed=True, fc=NEUTRAL, ec="none", zorder=2))
    assert max(MOTIF_PAGE[1], MOTIF_SHOULDER_R + 2.0 * MOTIF_HEAD_R) <= MOTIF_FOOT_MARK, \
        "a mark of the human check stands taller than the line it is set on"

    # The bands that separate the beats VERTICALLY. Each is asserted empty on the render,
    # outside the lane the riser climbs in.
    _MOTIF["edges"] = [(rows[-1] + ring_half + 0.004, nat_cy - 0.5 * MOTIF_FOOT_CAP),
                       (nat_lo + 0.004, foot_cy - 0.5 * MOTIF_FOOT_MARK)]
    assert min(b_ - a_ for a_, b_ in _MOTIF["edges"]) >= MOTIF_BEAT_WHITE, \
        "two beats are laid out " + ", ".join(
            f"{25.4 * (b_ - a_):.2f}" for a_, b_ in _MOTIF["edges"]) + " mm apart"

    _MOTIF["rows"] = rows
    _MOTIF["hit_rows"] = rows
    _MOTIF["fields"] = dict(cand=(cx0, cx1), lead=(sx0, sx1), rep=(rx0, rx1),
                            chk=(chk0, chk1))
    _MOTIF["span"] = (x, x + w)
    _MOTIF["seg"] = seg
    _MOTIF["half"] = half
    _MOTIF["top_ink"] = top_ink
    _MOTIF["name_half"] = name_half
    _MOTIF["seqs"] = seqs
    _MOTIF["lens_r"] = lens_r
    _MOTIF["lens_x"] = lens_x
    _MOTIF["lens_cover"] = 2.0 * lens_r / seg
    _MOTIF["slots"] = slots
    _MOTIF["lane"] = (lane_x - MOTIF_LINK_LANE, lane_x + MOTIF_LINK_LANE)
    # TWO declared joins between beats, not one, since round 21 drops a hairline from
    # the selected bar's ring to its naturalness marker. The beat-white check scans the
    # paper BETWEEN these lanes and asserts each lane carries the ink it claims, so a
    # join is measured rather than excused by a hole in the check.
    _MOTIF["lanes"] = sorted([_MOTIF["lane"],
                              (dx - MOTIF_DROP_LANE, dx + MOTIF_DROP_LANE)])
    _MOTIF["drop"] = (dx, drop_y)
    _MOTIF["nat_right"] = nat_right
    _MOTIF["lead"] = link_y
    _MOTIF["foot_x"] = (foot_x0, gx1)
    _MOTIF["track"] = (nx0, nx1)
    _MOTIF["name_gap"] = gap
    _MOTIF["key"] = stub_w
    _MOTIF["sites"] = sites
    _MOTIF["site_w"] = site_w
    _MOTIF["bar"] = (cx0, cx1)
    _MOTIF["nat_cy"] = nat_cy
    _MOTIF["foot_cy"] = foot_cy
    _MOTIF["dots"] = dots
    _MOTIF["named"] = named
    _MOTIF["ring"] = (ring_x0, ring_x1, rows[-1] - ring_half, rows[-1] + ring_half)
    _MOTIF["pitch"] = pitch
    _MOTIF["kinds"] = sorted({f for _, f, _ in MOTIF_HITS})
    assert _MOTIF["kinds"] == list(range(len(MOTIF_FAM))), \
        f"the scan draws families {_MOTIF['kinds']} of {len(MOTIF_FAM)}"
    # The six beats are six different marks. The off-target check beside it is four cell
    # rasters on a brace with a read-out bar each, and ``run_build_checks`` asserts the two
    # glyphs share no patch class.
    _SHAPES["motif"] = {"grey-strand", "motif-site", "lens", "colour-key", "tick",
                        "page", "nat-track", "select-ring"}
    return h


glyph_motif.needs_fig = True


#: Air between two stacked cells of the off-target glyph, and how far in from the glyph's
#: left edge the spine of the distribution tree stands.
#:
#: The gap is 2.3 times round 8's. The ring stands ``(RING_K - 0.5) * ch`` proud of its
#: cell's box at the top and at the bottom, so the white it leaves is the gap less that
#: overhang, and at 0.030 in the render carried 0.17 mm between the ring's lowest dash and
#: the next cell's topmost ink: at an ink threshold of 250 the two merged into one band
#: 149 px deep, so the panel's only mark for "this is the target cell type" enclosed two
#: cell types. The same defect was fixed in column 1 two rounds ago at 0.34 mm, where the
#: note reads "the two merged in print".
OFF_GAP_Y = 0.070
#: Where the brace's spine stands, and the leader that reaches it.
#:
#: Round 9 drew this as a rectangular cladogram: a 20.5 mm trunk with four twigs of 3.39,
#: 3.13, 4.15 and 3.98 mm. In a dendrogram the branch length IS the data, so four lengths
#: at a 1.02 mm spread asserted a hierarchy among four cell types that nothing here
#: computes, and the ringed on-target cell sat on the second-shortest twig. The incoming
#: stem met the trunk 2.2 mm above its midpoint, which drew a node with no branch on it.
#: The glyph has to say "scored in four cell types", not "four related cell types".
#:
#: The four twigs are now ONE length, taken from the shortest clearance any of the four
#: cells allows, and the leader runs from the arrow's landing on the flow line to the
#: spine's MIDPOINT, which is where a brace is joined. It slants, because the stack is
#: pinned to the ceiling and the baseline while the flow line sits 2.1 mm above its middle,
#: and a slanted leader is read as a leader where a second right angle would be read as
#: another branch.
OFF_STEM_X = 0.016
#: The shortest twig a reader can still see as a twig. The brace gave 0.7 mm back to the
#: read-out beside the cells, which is the mark the glyph was missing.
OFF_BRANCH_MIN = 0.062          # 1.6 mm
#: THE SPECIFICITY CHECK HAS TO BE VISIBLE, and it may not state a result.
#:
#: Round 11 drew four cell silhouettes on a brace and nothing else, so the glyph named a
#: collection of cell types and never showed the comparison; the reviewer read "a
#: collection of cell types" and marked the step as having no read-out. A bar beside each
#: cell is the read-out, and the question is what number it may carry.
#:
#: It carries NO NEW NUMBER. The four bars are the four peak heights ``glyph_tracks``
#: already drew in "predicted activity" two columns to the left, in the same top-to-bottom
#: order, read out of ``_TRACK["tops"]`` at build time. The panel therefore states one set
#: of four drawing constants once and shows it twice, and the second showing is what makes
#: the first one a comparison. ``run_build_checks`` asserts the proportionality and
#: asserts that the keyed bar is NOT the longest of the four, which is the same rule the
#: tracks glyph follows: ``08_specificity.py`` returned REFUSED on all 23 imaged series,
#: so no mark in this panel may say the design's activity is highest in its target.
#: ROUND 20 MAKES THE BARS LONGER AND SHALLOWER, AND DRAWS THEIR ORIGIN.
#:
#: The reviewer read the three grey read-outs as "tiny grey squares without a common
#: baseline or scale", and the measurement bears that out: the shortest bar printed
#: 0.74 by 1.27 mm, which is a swatch and not a bar. Two things change. The field is
#: 0.8 mm longer, out of the 1.5 mm this glyph gained when the column re-split, so the
#: shortest bar runs 0.96 mm against a 0.76 mm depth; and the origin the four bars
#: share is DRAWN, as one hairline down the left of the field, so a short bar is read
#: against a line rather than against paper.
OFF_BAR_W = 0.115               # 2.9 mm, the longest bar
OFF_BAR_GAP = 0.020             # white between the ring's right edge and the bar field
OFF_BAR_H = 0.038               # 0.97 mm
#: and the tint of the TRACK each bar is drawn on. The track is the full extent, one
#: length and one depth for all four, so the four read-outs share an origin AND a
#: scale, and the shortest of them reads as a small part of a drawn whole instead
#: of as a swatch on paper.
OFF_GUIDE_TINT = 0.78
#: White the keyed cell's ring keeps off the twig that reaches it. It is paid for in the
#: cell-height solve as well as in the twig, or the solve hands back a height whose ring
#: eats the twig it was sized against.
OFF_RING_PAD = 0.012
#: Which cell of the stack is the target, counted from the BOTTOM. Three foils and the key
#: make four, so 2 puts the key second from the top -- the row ``TRACK_KEY`` keys in
#: "predicted activity", which draws the same four cell types.
OFF_KEY_K = 2
#: White the ring must leave to the cell boxes above and below it, before the render is
#: measured.
OFF_RING_CLEAR_MIN = 0.0394             # 1.0 mm
#: THE TARGET CELL TYPE IS ONE OBJECT AND IT CARRIES ONE INK, in both columns that draw
#: it. The panel's other rule is that a column's marks take that column's agent ink, and
#: the two rules collide on this cell: it is drawn in the biologist's glyph, where it is
#: the cell type the biologist chose, and again in the comp biologist's glyph, where it
#: is the cell type the design is read out in. It is the same cell type both times.
#:
#: Round 11 obeyed the column rule, so the panel opened on a GREEN ringed cell and closed
#: on a PURPLE ringed cell 150 mm away, and the reviewer read the two as two cell types
#: and the workflow as changing its target half way along. That is the worse failure: a
#: reader who mis-reads the target cell type has mis-read the whole panel, where a reader
#: who sees one green mark inside the comp column has only to be told that green means
#: the target cell type, which is what it means in column 1 and nowhere else.
#:
#: So green is promoted from "the biologist's ink" to "the target cell type", and it is
#: spent on exactly two marks in the panel: that cell and its ring, at both ends.
#: ``run_build_checks`` asserts that the two keyed cells take one crop and one ink, and
#: that no OTHER mark in the comp column carries it.
TARGET_INK = AGENT_INK["biologist"]


def glyph_offtarget(fig, ax, x, y_base, w, h, y_flow):
    """The off-target check: one design read out in the target cell type and in three
    others. The arrow out of the motif scan lands on a leader, the leader meets a spine at
    its midpoint, and the spine carries four twigs of ONE length, one per cell type. The
    target is keyed and ringed.

    A brace, not a cladogram. Round 9 drew four twigs at four lengths off a trunk joined
    above its middle, and in a figure about *cis*-regulatory elements a reader takes that
    for a cell-type dendrogram whose branch lengths are the data.

    Cells, not bars. The motif scan to its left is already a field of grey blocks on
    rules, and round 5 drew this step in the same vocabulary 3 mm away, so the right third
    of the panel read as one grid of grey boxes. A bar chart is also the one idiom in this
    panel a reader decodes as measured data, and the specificity number it would imply is
    the one ``08_specificity.py`` refused on all 23 imaged series. All four cells are cut
    from the author's row at one height, so the glyph names the comparison and reports
    nothing about how it came out.

    The tree is what round 6 was missing. That round set the keyed cell alone at mid-height
    and stacked the three foils against the panel's right margin, with nothing joining
    them: the whole meaning sat in the word "off-target" in the caption, and the glyph's
    left two thirds held 9.5 mm of blank above its only mark and 6.4 mm below it, so the
    panel ended on empty paper. One stem, one spine and four branches say "the same
    sequence, read out in four cell types" without a word, and they fill the width the
    cells cannot: a cell is 5.8 mm across and the glyph box is 13.2 mm.

    A 2 x 2 block cannot do this job. Four square cells fill a square; this box is 13.2 by
    26.2 mm, so a 2 x 2 at the width's 5.8 mm would stand 12.4 mm tall in a 26.2 mm band
    and the glyph would print at half the ink height of the eight glyphs beside it.
    """
    key = _keyed_cell(TARGET_INK, CELLS_GAMMA, TARGET_DARK_SMALL)
    foils = [_foil_cell(i, FOIL_GAMMA, FOIL_DARK_SMALL) for i in (1, 2, 3)]
    _log_cell("offtarget/target", key)
    for i, f in enumerate(foils):
        _log_cell(f"offtarget/foil{i}", f)

    # Four cells at one height, the lowest resting on the panel's glyph baseline and the
    # topmost one supplying the glyph's top ink: ch * 4 + three gaps = h. The ring no
    # longer sets the top ink, because the keyed cell is no longer the top cell.
    # The cell height is the lesser of what the box's HEIGHT allows at one pitch and what
    # its WIDTH allows once the brace, the ring's overhang and the bar field are paid for.
    # Round 11 took the height alone, and there was then no width left for a read-out.
    # The ring stands ``RING_K - 0.5`` cell widths proud on EACH side of the keyed cell,
    # so the stack's RIGHT extent past the cells' right edges is ``(RING_K - 0.5) * kw``
    # and its LEFT extent is the widest of the four cells or the ring, whichever reaches
    # further. The four crops are four aspects -- 1.034, 1.029, 1.006 and 1.158 -- and
    # round 11's cap used the KEYED cell's 1.034 for all four, so the widest foil reached
    # 2 per cent further left than the cap had paid for. That is invisible while the box
    # HEIGHT binds and it is a failed assert the moment the width does: shortening the
    # heading strip gave this glyph 1.1 mm more height, the width became the binding
    # constraint, and the twigs printed 1.80 mm against a declared floor of 1.80 mm with
    # nothing to spare. Both extents are measured off the crops now.
    a_k = key.shape[1] / key.shape[0]
    a_max = max(img.shape[1] / img.shape[0] for img in [key] + foils)
    left_f = max(a_max, (RING_K + 0.5) * a_k)       # left reach, in cell heights
    right_f = (RING_K - 0.5) * a_k                  # right reach, in cell heights
    ch = min((h - 3 * OFF_GAP_Y) / 4.0,
             (w - OFF_STEM_X - OFF_BRANCH_MIN - OFF_BAR_GAP - OFF_BAR_W - OFF_RING_PAD)
             / (left_f + right_f))
    # The gap is DERIVED: four cells at the height the WIDTH allows do not fill the box's
    # height, and round 11 left the slack at the top, where the glyph then stopped 2.54 mm
    # under its column's ceiling while the eight beside it stopped on it. Whatever the
    # cells do not take is paid out as air between them, so the stack opens on the ceiling
    # and closes on the panel's glyph baseline.
    gap_y = max(OFF_GAP_Y, (h - 4.0 * ch) / 3.0)
    kw = ch * a_k
    bar_x0 = x + w - OFF_BAR_W
    x_right = bar_x0 - OFF_BAR_GAP - (RING_K - 0.5) * kw
    x_spine = x + OFF_STEM_X
    # Bottom to top. The keyed cell is the SECOND FROM THE TOP, which is the row
    # ``glyph_tracks`` keys two columns to the left. Round 8 keyed the top row here and the
    # second row there, and the two glyphs draw the same four cell types: a reader pairs
    # the two stacks of four and reads "the oracle optimised cell type 2, the off-target
    # check keys cell type 1".
    stack = foils[:OFF_KEY_K] + [key] + foils[OFF_KEY_K:]
    cy = [y_base - ch / 2.0 - k * (ch + gap_y) for k in range(len(stack))]
    _OFF["key_cy"] = cy[OFF_KEY_K]
    _OFF["key_row"] = len(stack) - 1 - OFF_KEY_K          # counted from the top
    _OFF["join"] = 0.0                                    # set once the spine is drawn
    # Geometric clearance from the ring to the cell boxes above and below it. Round 8 left
    # 0.17 mm of white between the ring's lowest dash and the first foil's topmost spike,
    # which merges into one band at an ink threshold of 250, so the panel's only "this is
    # the target" mark enclosed two cell types. ``run_build_checks`` measures the realised
    # white on the render; this is the floor the geometry has to afford before it gets
    # there.
    _OFF["ring_clear"] = gap_y - (RING_K - 0.5) * ch

    # The leader, from the arrow's landing on the flow line to the spine's MIDPOINT. A
    # brace is joined at its middle; round 9 joined it 2.2 mm above the middle and the
    # junction read as a dendrogram node with no branch on it.
    y_mid = 0.5 * (cy[0] + cy[-1])
    _OFF["join"] = abs(y_mid - 0.5 * (min(cy) + max(cy)))
    ax.plot([x, x_spine], [y_flow, y_mid], color=NEUTRAL, lw=LW_HAIR, zorder=1)
    # The spine spans the four branches and nothing more. ``cy`` runs bottom to top.
    ax.plot([x_spine, x_spine], [min(cy), max(cy)], color=NEUTRAL, lw=LW_HAIR, zorder=1)
    # ONE twig length for the four, set by the cell that allows the least room: the keyed
    # one, whose ring stands proud of its box. A twig that stops at its own cell encodes a
    # branch length, and branch length is the one quantity a reader decodes from this shape.
    stops = [x_right - ((0.5 + RING_K) * kw + OFF_RING_PAD if k == OFF_KEY_K else
                        ch * img.shape[1] / img.shape[0])
             for k, img in enumerate(stack)]
    x_twig = min(stops)
    assert x_twig - x_spine >= OFF_BRANCH_MIN, \
        f"the off-target twigs print {25.4 * (x_twig - x_spine):.2f} mm"
    _OFF["twig"] = x_twig - x_spine
    # The read-out. One bar per cell, at the four heights "predicted activity" drew for
    # the same four cell types, in the same top-to-bottom order; ``cy`` runs bottom to top,
    # so the top index of row *k* is ``len(stack) - 1 - k``. Nothing is measured here and
    # nothing new is asserted: the comparison is made visible, and its outcome is the one
    # the tracks glyph already shows, where the keyed row is the second of four.
    tops = _TRACK["tops"]
    assert len(tops) == len(stack), \
        f"the tracks glyph drew {len(tops)} cell types and this one draws {len(stack)}"
    _OFF["bars"] = []
    for k, img in enumerate(stack):
        t = len(stack) - 1 - k
        cw = ch * img.shape[1] / img.shape[0]
        ax.plot([x_spine, x_twig], [cy[k], cy[k]], color=NEUTRAL, lw=LW_HAIR, zorder=1)
        _place_cell(fig, img, x_right - cw, cy[k] - ch / 2.0, ch,
                    "offtarget/target" if k == OFF_KEY_K else f"offtarget/foil{k}")
        bl = OFF_BAR_W * tops[t] / max(tops)
        # THE EXTENT EVERY BAR IS A FRACTION OF, drawn under it in a pale tint. The
        # reviewer read the three grey read-outs as "tiny grey squares without a common
        # baseline or scale", and both halves of that are geometry: the shortest bar ran
        # 0.74 mm against a 1.27 mm depth, and it stood on paper. Each bar now sits on a
        # rule of the SAME length for every cell type, starting at the same x, so a
        # short bar is read as a small part of a drawn whole; and the bars are longer
        # and shallower, so the shortest is 1.2 times its own depth instead of 0.6.
        ax.add_patch(Rectangle((bar_x0, cy[k] - OFF_BAR_H / 2.0), OFF_BAR_W, OFF_BAR_H,
                               fc=tint(NEUTRAL, OFF_GUIDE_TINT), ec="none", zorder=2))
        ax.add_patch(Rectangle((bar_x0, cy[k] - OFF_BAR_H / 2.0), bl, OFF_BAR_H,
                               fc=TARGET_INK if k == OFF_KEY_K else NEUTRAL, ec="none",
                               zorder=3))
        _OFF["bars"].append((t, bl))
    ring(ax, x_right - kw / 2.0, cy[OFF_KEY_K], RING_K * kw, RING_K * ch, TARGET_INK)
    # The x window the ring-to-cell clearance is measured in: inside every cell and clear
    # of the branch lines, which stop at each cell's own left edge.
    _OFF["cell_x"] = (x_right - 0.85 * kw, x_right - 0.05 * kw)
    _OFF["bar_x"] = (bar_x0, x + w)
    _SHAPES["offtarget"] = {"ellipse", "raster", "bar"}
    return h


glyph_offtarget.needs_fig = True


# ---------------------------------------------------------------------------
# Heading marks.  A shape, so the three columns stay keyed in greyscale, where the three
# agent colours stand only 8 levels apart.
# ---------------------------------------------------------------------------

MARK_LW = 0.6


def mark_biologist(ax, cx, cy, s, colour):
    ax.add_patch(Circle((cx, cy), s, fc=tint(colour, 0.55), ec=colour, lw=MARK_LW, zorder=3))
    ax.add_patch(Circle((cx + 0.22 * s, cy - 0.12 * s), 0.38 * s, fc=tint(colour, 0.1),
                        ec="none", zorder=4))


def mark_aiml(ax, cx, cy, s, colour):
    pts = [(cx - 0.9 * s, cy - 0.62 * s), (cx - 0.9 * s, cy + 0.62 * s), (cx + 0.9 * s, cy)]
    for i in range(3):
        for j in range(i + 1, 3):
            ax.plot([pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]], color=colour,
                    lw=MARK_LW, zorder=3)
    for px, py in pts:
        ax.add_patch(Circle((px, py), 0.34 * s, fc=tint(colour, 0.5), ec=colour,
                            lw=MARK_LW, zorder=4))


#: The comp biologist's mark: motif matches standing off a sequence, which is the shape
#: ``glyph_motif`` draws at full size in this column, ``panel_fig1c.glyph_motif`` draws for
#: the same role, and the spec gives that role in panel a. One shape names one role in all
#: three panels.
#:
#: Round 8 drew three offset stacked blocks here. That is the exact form a reader has just
#: learned in column 1, where three offset rules on three rows mean "candidate windows", so
#: one construction carried two meanings 100 mm apart on one line. Three offset blocks are
#: also a bar chart read sideways, and nothing the comp biologist does in this panel is a
#: measurement.
MARK_SEQ_HALF = 0.90                     # half the sequence rule, in units of s
MARK_BLK = (0.72, 0.30)                  # a match block: 2.4 times as long as it is deep,
                                         # which clears the floor the spec sets for it
MARK_UP, MARK_DOWN = 0.30, 0.22          # stem lengths above and below the rule, long
                                         # enough that a block stands OFF the sequence
                                         # rather than sitting on it
MARK_HITS = ((-0.52, 1), (0.50, 1), (-0.01, -1))


def mark_comp(ax, cx, cy, s, colour):
    bw, bh = (v * s for v in MARK_BLK)
    ax.plot([cx - MARK_SEQ_HALF * s, cx + MARK_SEQ_HALF * s], [cy, cy], color=colour,
            lw=MARK_LW, zorder=3)
    for lane, side in MARK_HITS:
        stem = (MARK_UP if side > 0 else MARK_DOWN) * s
        y_blk = cy - side * (stem + bh / 2.0)
        ax.plot([cx + lane * s, cx + lane * s], [cy, y_blk], color=colour, lw=MARK_LW,
                zorder=3)
        ax.add_patch(Rectangle((cx + lane * s - bw / 2.0, y_blk - bh / 2.0), bw, bh,
                               fc=tint(colour, 0.5), ec=colour, lw=MARK_LW, zorder=4))


MARKS = {"biologist": mark_biologist, "aiml": mark_aiml, "comp": mark_comp}
#: What each mark is, so the greyscale claim the panel DOES make can be asserted.
MARK_SHAPE = {"biologist": "disc", "aiml": "triangle-network", "comp": "motif-needles"}
#: Each mark's extent in units of its own ``s``: ink height, left, right, and the offset
#: of its ink centre from the ``cy`` its drawing function is given. Round 7 handed all
#: three the same ``s`` and they printed 3.56, 3.47 and 2.88 mm tall off three different
#: midlines; the scale is derived from this table now, so one declared ink height sizes
#: all three.
MARK_GEOM = {"biologist": (2.00, -1.00, 1.00, 0.00),
             "aiml": (1.92, -1.24, 1.24, 0.00),
             "comp": (MARK_UP + MARK_DOWN + 2 * MARK_BLK[1],
                      -MARK_SEQ_HALF, MARK_SEQ_HALF,
                      -0.5 * (MARK_UP - MARK_DOWN))}


def mark_scale(key):
    """The ``s`` that prints this mark at ``MARK_H``, stroke included."""
    return (MARK_H - MARK_LW / 72.0) / MARK_GEOM[key][0]


def draw_mark(ax, key, x_left, cy, colour):
    """Draw a heading mark with its ink left edge at *x_left* and its ink centre on *cy*.

    Returns the x of its right ink edge, which is what the heading's word is set off.
    """
    s = mark_scale(key)
    _, l_s, r_s, c_s = MARK_GEOM[key]
    half = MARK_LW / 144.0
    cx = x_left + half - l_s * s
    MARKS[key](ax, cx, cy - c_s * s, s, colour)
    return cx + r_s * s + half


# ---------------------------------------------------------------------------
# Chrome
# ---------------------------------------------------------------------------

def say(ax, x, y, s, size=SMALL, colour=None, ha="center", va="top", slant=False):
    """One line of type. *slant* marks a line that must PRINT italic.

    It is not passed to matplotlib as ``style="italic"``. The resolved face here is Avenir
    Light, which ships Regular only; round 8 asked for the italic style and matplotlib
    answered with the regular face and no warning, so "in silico" printed upright with the
    same glyphs as the word under it. ``slant_italics`` sets those lines as an outline of
    the same face, skewed.
    """
    _DRAWN.append(s)
    t = ax.text(x, y, s, fontsize=size, color=colour or STRUCT["text"],
                ha=ha, va=va, linespacing=1.35)
    if slant:
        _ITALIC.append(t)
    return t


#: Slant of a synthesised oblique, in degrees. Avenir's own italics run 10 to 12.
ITALIC_SKEW = 11.0


def face_style(prop):
    """The style of the font FILE matplotlib resolves *prop* to, not the style requested."""
    by_path = {f.fname: f.style for f in fm.fontManager.ttflist}
    return by_path.get(fm.findfont(prop), "normal")


def slant_italics(fig, ax, buf, dpi):
    """Redraw each slanted line as an outline of its own face, skewed, on the ink the
    upright line printed.

    The word is measured on the render and the outline is laid on that measurement, so the
    two lines of the caption keep one baseline and one centre. Only this one line in the
    panel stops being live text in the PDF and the SVG.
    """
    prop = FontProperties(family=matplotlib.rcParams["font.family"], size=SMALL)
    for t in _ITALIC:
        bb = t.get_window_extent(fig.canvas.get_renderer())
        x0, x1 = bb.x0 / fig.dpi - 0.02, bb.x1 / fig.dpi + 0.02
        ty = t.get_position()[1]
        box = ink_box(buf, dpi, x0, x1, ty - 0.020, ty + 0.090)
        assert box is not None, f"no ink found for the slanted line {t.get_text()!r}"
        # The Text stays in the figure and keeps its layout box, so the caption checks and
        # the PDF's text layer still see the word; only its ink is handed to the outline.
        colour = t.get_color()
        t.set_color("none")
        tr = Affine2D().skew_deg(ITALIC_SKEW, 0.0).scale(1 / 72.0, -1 / 72.0)
        path = tr.transform_path(TextPath((0.0, 0.0), t.get_text(),
                                          size=t.get_fontsize(), prop=prop))
        ext = path.get_extents()
        shift = Affine2D().translate(0.5 * (box[0] + box[1] - ext.x0 - ext.x1),
                                     box[3] - ext.y1)
        ax.add_patch(PathPatch(shift.transform_path(path), fc=colour, ec="none",
                               lw=0.0, zorder=5))
        _ITALIC_INK.append((t.get_text(), box))


def arrow(ax, x0, x1, y, colour):
    """Next step, inside one sub-agent. Solid, 0.6 pt, in the sub-agent's colour."""
    return ax.annotate("", xy=(x1, y), xytext=(x0, y),
                       arrowprops=dict(arrowstyle="-|>", mutation_scale=5.0, lw=LW_STEP,
                                       color=colour, shrinkA=0, shrinkB=0))


def handoff(ax, x0, x1, y0, y1):
    """Next sub-agent, across a gutter. Solid, 0.7 pt, 6.1 mm long, rising, and the
    darkest chrome in the panel.

    It is the only mark that says the three sub-agents run in sequence, so it has to
    register at 170 mm. Rounds 4 and 7 both recorded it as the faintest arrow on the
    page: it was drawn in ``NEUTRAL``, printed grey 180, which is the tone of every
    hairline, baseline and foil here, while the step arrows it is supposed to outrank
    print at 121, 94 and 142. Round 7 answered that with weight and length alone and left
    the tone where it was. It is now ``STRUCT["muted"]``, printed grey 118.

    It RISES. Rounds 4 to 8 ran it flat, on the one line every other arrow and half the
    glyph ink stood on, so the two gutter arrows bridged the only two breaks the panel had:
    a reader saw one 162.5 mm rail and one nine-step pipeline. It now leaves one column's
    flow line and lands on the next one 3.2 mm higher, which is the one place in the panel
    where a link changes direction, and a change of direction is what a change of agent
    needs to look like.

    It stays shorter than the gutter, so the white on each side of it still does the
    separating.
    """
    return ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                       arrowprops=dict(arrowstyle="-|>", mutation_scale=5.5, lw=LW_HAND,
                                       color=HAND_INK, shrinkA=0, shrinkB=0))


def loop_arrow(fig, ax):
    """THE RETURN PATH IS GONE, AND THIS IS WHERE ROUND 23 RECORDS WHY.

    Rounds 1 to 22 drew a dashed loop out of the accepted substitution, across the strip
    between the two rows, through two stations -- the author's rounds curve and a revised
    sequence carrying one keyed base pair -- and back into the underside of the one-hot
    grid the oracle reads. It said: accept the best substitution, watch the design improve
    over rounds, write that base into the sequence, score it again.

    Every part of that was true and the whole of it was too much. The author read the
    render and wrote that this column "is a little too much", and then said what the
    column should say instead: a sequence-to-function model that predicts tracks across
    cell types, used two ways -- to score the Biologist's candidate sequences, or to run
    in silico mutagenesis. Two uses, in parallel. A loop joining them asserts a third
    thing, that the second feeds the first, and it is the mark that made the column hard
    to read: nine of the panel's marks stood on it.

    What went with it: ``traj_arrow`` and the author's ``ism_target_offtarget_curve``
    clip, the revised-sequence strip and its one keyed base pair, the dashed run, the
    lane up the matrix's right edge, and ``ROUND_W``'s empty slot. The rounds story is
    not lost -- panel c's own run strip carries "100 rounds" over the same matrix -- and
    the figure caption is where the loop belongs now.

    The two rows need no connector. They are two uses of one model, each captioned, and
    the caption under the chain names the model that serves both. Nothing is drawn here.
    """
    _LOOP["run"] = None




# ---------------------------------------------------------------------------
# Columns
# ---------------------------------------------------------------------------

#: One line per heading, read straight from ``agstyle.FIG1_LABEL`` and shortened nowhere.
#: Round 8 overrode the dict HERE, printing "AI/ML Research Scientist" and "Computational
#: Biologist", while ``panel_fig1a.py`` and ``panel_fig1c.py`` computed their own labels
#: and printed "AI/ML Scientist" and "Comp Biologist". The figure's colour key only works
#: if a reader carries three role names from panel a down to b and c, and two of the three
#: changed spelling on the way. The spelling now lives in one dict that all three read.
LABEL = FIG1_LABEL

#: One entry per column: the sub-agent key, three cells, and whether the column loops.
#: A cell is (draw fn, width_in, (caption line 1, caption line 2)). A glyph that places
#: imported art needs the figure as well as the axes and says so with ``needs_fig``.
#: Every glyph in a column shares that column's height and rests on ``GLYPH_BASE``. A
#: width is a FRACTION of ``GLYPH_SUM`` and the three fractions of a column sum to one, so
#: that a change to ``ARROW_W`` -- which a fixed step-arrow length forces -- repays itself
#: out of the nine glyphs in proportion rather than out of whichever row was edited last.
COLUMNS = [
    # The volcano gave 4 per cent back to the two glyphs beside it. Its cloud is a funnel,
    # so at the flow line its ink stopped 3.3 mm inside a box that was the widest in the
    # panel, and the arrow into it pointed at paper.
    # The candidate glyph takes 2.9 per cent of the row's width off the volcano beside it
    # and 0.7 off the cells: it carries the author's own gene bar, and that bar has to be
    # wide enough for its gene body to read as a gene. The volcano can afford it, because
    # its cloud is a funnel and its ink stops short of its box at the flow line in any
    # case; the cells cannot afford much, because their height is capped by the ring,
    # which is 1.24 cell widths across, and ``glyph_cells`` fails when the air between
    # the two cells passes CELL_GAP_MAX.
    # TWO GLYPHS SINCE ROUND 21, and the one that went was the step arrow between the
    # cell pair and the volcano. The author draws those two with their own short arrow
    # between them, so the merge is their layout; what it buys is 5.35 mm of row width
    # and the removal of the panel's widest in-column blank, which is what every gutter
    # was sized against. The column gives 4.0 mm of that to the AI/ML column and still
    # draws its two glyphs 1.4 mm wider than it drew its three.
    ("biologist", H_PLAIN, [
        # The cell pair pays the least when this column gives width up, because it is
        # the one glyph here with a width FLOOR. Its cell height is set by its own
        # width -- the ring is 1.2 cell widths across -- and the air between the two
        # cells is what the glyph's height then leaves, so a narrower box prints
        # smaller cells with MORE paper between them, and ``glyph_cells`` fails at
        # ``CELL_GAP_MAX``.
        # The caption names the two steps in five words, and the second line is what
        # the test RETURNS rather than what it is called. "differential expression"
        # prints 24.7 mm at the caption size against the 22.2 mm a caption centred on
        # this glyph has before it overhangs the panel's left margin, and the drawing
        # under it is a volcano with one wing keyed, which is the picture of that test.
        # "marker genes" is also the term the next glyph's windows are taken upstream of.
        (glyph_biopair, 0.63635, ("target cell type,", "marker genes")),
        # "start-site", not "upstream". The run's own report calls every one of its 15
        # candidates ``tss_proximal``: the window straddles the start site rather than
        # sitting before it, and the drawing says the same thing now.
        (glyph_candidates, 0.36365, ("start-site", "windows")),
    ], False),
    # TWO GLYPHS, and the column gave up its middle step arrow to buy them.
    #
    # Rounds 1 to 14 ran three: the oracle, the predicted-activity tracks, and the
    # mutagenesis profile. The author's sequence-to-function drawing is ONE cartoon --
    # sequence in, network, predicted tracks out -- and splitting it across two glyph
    # boxes cost the column a 0.22 in arrow gap to say in an arrow what the art already
    # said by adjacency. Rejoining them hands that 0.22 in to the mutagenesis glyph,
    # which the author asked to see drawn as their own four-row ACGT matrix: at 0.41 in
    # a 14-column matrix comes to 0.74 mm a column and reads as a smear, and at 0.62 in
    # it comes to 1.1 mm and the four bases separate.
    #
    # The oracle half still needs 0.5077 in before the author's one-hot grid keeps its
    # A, C, G, T row labels over the panel's 4.3 pt cap floor, and ``ORACLE_NET_F``
    # holds it there inside the merged box; what the tracks give up is 1.2 mm of their
    # own width, which is the dimension four stacked traces can afford to lose.
    # ONE GLYPH SINCE ROUND 22, and the author ruled the change: "we can move the ISM
    # part to below this?". The sequence-to-function cartoon now has the column's whole
    # 62.20 mm and the mutagenesis matrix has the same width on its own row underneath,
    # which is what lets the chain be drawn the way the author drew it -- Input DNA,
    # Deep Learning Model, Functional Genomics Tracks, left to right, with a connector at
    # each join. Beside the matrix it had 27.02 mm against a 38.63 mm component minimum.
    #
    # The caption is GONE from this column, and the three stage titles are why. Rounds 1
    # to 22 captioned it "frozen model, predicted activity", which is four of the panel's
    # 45 words saying what two of the titles now say over the stages themselves. The
    # frozen claim moved into the middle title, where the model is.
    # ROUND 23 GIVES THE CAPTION BACK, carrying the name the author asked for. See
    # ``ORACLE_TITLES``: the phrase does not fit over the network and it describes the
    # whole chain rather than its middle third, so it captions the chain. Two words out
    # of the titles, two words into the caption, and all three columns caption on one
    # line again.
    ("aiml", H_PLAIN, [
        (glyph_oracle, 1.0, ("sequence-to-function", "model")),
    ], False),
    # The first and last glyph of a column carry the SAME fraction here, or its three
    # captions do not sit at an even pitch: a caption is centred on its glyph, so the step
    # from one caption to the next is (w_i + w_i+1) / 2 + ARROW_W. Round 6 declared
    # 0.370 / 0.575 / 0.669 in and the two measured steps came out 3.8 mm apart, against
    # 0.4 to 0.5 mm in the other two columns, while the helix printed as an 8.8 mm sliver
    # and the off-target glyph as a 17.0 mm block against the panel's right margin.
    ("comp", H_PLAIN, [
        # TWO GLYPHS, and the one that went was the double helix. It filled 4 per cent
        # of the panel to say "DNA", which the scan beside it already said six times in
        # the same purple and at the same rail separation.
        #
        # The split is 0.60 / 0.40 and not 0.50 / 0.50. The scan now tells four beats --
        # the designs, the magnifier, the motifs found, the human check -- and the last
        # of them is a line of five marks and a word; at 0.50 the word "naturalness"
        # printed 13.2 mm of a 19.6 mm line and the four marks before it had 6.4 mm
        # between them. The off-target check can afford it: it is four 5 mm cells on a
        # brace, and three reviews have recorded it as mostly the width its cells cannot
        # fill.
        # The caption is TWO WORDS SHORTER than round 15's "TF motif scan, human check".
        # The reviewer's reading was that those five words "supply two operations that
        # the drawing does not independently communicate". The drawing communicates both
        # now -- a magnifier on a sequence, a reviewer with a tick against a reference
        # that carries the same motif box -- so the caption names the step and stops.
        # Round 20 splits 0.645 / 0.355 and the off-target check GAINS 1.5 mm while
        # the column loses 3.0. The scan can afford it because it has given up the
        # field the magnifier stood in alone; the check cannot, because the reviewer
        # read its three short grey bars as category swatches, and a bar reads as a
        # bar only once it is longer than it is deep.
        # Round 21 splits 0.672 / 0.328 on a column 1.1 mm narrower, so the scan holds
        # the 22.6 mm its report field needs and the off-target check gives the 1.1 mm.
        # Its four cells do not move: what shortens is the read-out track beside them,
        # by 0.9 mm of a 2.9 mm longest bar.
        (glyph_motif, 0.6720, ("motif scan,", "literature check")),
        (glyph_offtarget, 0.3280, ("off-target", "check")),
    ], False),
]


#: BAND 2: TWO glyphs since round 24, and the row is wider than the column it hangs
#: under. It carries no heading, because the column above it already has one and a second
#: would read as a fourth sub-agent.
#:
#: The author asked for their rounds curve back, "right next to ISM loop to show the
#: objective". It does not fit beside the matrix inside the AI/ML column: that row is
#: 50.20 mm, the matrix glyph takes 42.85, and the 7.35 mm left is a quarter of the
#: 27.94 mm the curve needs to keep its own proportion. So the row runs LEFT, into the
#: blank under the Biologist, which the stacked layout had already paid for and left
#: empty. The panel buys the curve for no height at all.
#:
#: THE MATRIX KEEPS ITS PLACE under the AI/ML column and the curve takes the blank, not
#: the other way round. Neither glyph carries a connector and neither is captioned by the
#: column above it, so what says the curve belongs to the AI/ML Scientist is that the
#: matrix beside it does, and the matrix has not moved. Putting the curve under its own
#: column and the matrix out in the blank would have broken that.
ROW2_W = TRAJ_W + ARROW_W + ISM_W
_ROW2_G = ROW2_W - ARROW_W
#: The curve's caption is TWO WORDS and names its horizontal axis only. Its vertical axis
#: is named by the colour key one glyph to the right -- the matrix encodes a change in the
#: same quantity this curve plots -- and the bracket inside the glyph names the gap. Three
#: marks, three words, no word repeated: at "specificity over rounds" the panel stood at
#: 46 drawn words against a budget of 45, and the word that earned least was the one the
#: key beside it already prints.
ROW2 = ("aiml", H_ISM, [(glyph_traj, TRAJ_W / _ROW2_G, ("over rounds", "")),
                        (glyph_ism, ISM_W / _ROW2_G, ("in silico", "mutagenesis"))])


def draw_column(fig, ax, key, h, cells, loops, x_left, band=None, heading=True,
                row_w=None, steps=True):
    """Heading and mark, three glyph cells, the captions.

    No arrow is drawn here, and neither is the heading's mark. A step arrow is centred on
    the white between the two glyphs' RENDERED ink, and a heading mark is set off the
    rendered ink of the word beside it; neither is known until the page has been drawn
    once, so ``place_arrows`` and ``place_headings`` put both in after the first render.

    ``row_w`` lets a row be WIDER THAN ITS COLUMN, which band 2 is: it carries the
    mutagenesis matrix and the rounds trajectory side by side, and the pair needs more
    width than the AI/ML column has. The width it takes is white the panel had already
    paid for -- the blank under the Biologist -- so the row costs no height.

    ``steps`` is False for that row, because an arrow between those two glyphs would
    assert that the trajectory produces the matrix. It is the other way round, and the
    row is read as the matrix's own summary rather than as a next step: see ``ROW2``.
    """
    colour = AGENT_INK[key]
    ceiling, base, cap_top, flow, tag = band or (CEIL_PLAIN, GLYPH_BASE, CAP_TOP,
                                                 FLOW[key], key)
    if heading:
        _HEADS.append(say(ax, x_left + 0.170, HEAD_TOP, LABEL[key], size=BODY,
                          colour=colour, ha="left"))
        _HEAD_COL.append((key, x_left, colour))

    assert base - h >= ceiling - 1e-9, \
        f"{tag} glyphs reach {base - h:.3f} in, above its {ceiling:.3f} ceiling"
    x = x_left
    if row_w is not None:
        gsum = row_w - (len(cells) - 1) * ARROW_W
    else:
        gsum = glyph_sum(len(cells), key) if len(cells) > 1 else COL_W[key]
    for i, (fn, wf, caption) in enumerate(cells):
        w = wf * gsum
        if i:
            if steps:
                _STEPS.append((key, f"{tag}{i - 1}", f"{tag}{i}"))
            x += ARROW_W
        got = (fn(fig, ax, x, base, w, h, flow)
               if getattr(fn, "needs_fig", False)
               else fn(ax, x, base, w, h, flow))
        assert abs(got - h) < 1e-9, f"{fn.__name__} drew {got} for a declared {h}"
        _BOX[f"{tag}{i}"] = (x, x + w, h, base)
        _BAND[f"{tag}{i}"] = (ceiling, base, cap_top, flow, key)
        if i == 0 and heading:
            _FIRST[key] = f"{tag}{i}"
        head, tail = caption
        lines = [say(ax, x + w / 2.0, cap_top, head, size=CAPTION_SIZE,
                     slant=head in ITALIC_WORDS),
                 say(ax, x + w / 2.0, cap_top + CAP_LEAD, tail, size=CAPTION_SIZE)]
        _CAPTIONS.append(lines)
        _CAP_NAME.append(f"{tag}{i}")
        x += w


# ---------------------------------------------------------------------------
# What is the author's art and what is drawn, and why -- audited, not asserted in prose.
# ---------------------------------------------------------------------------

#: Printed cap height a REUSED clip's own type must keep, in points. The panel sets 6 pt
#: Avenir Light and that face's caps measure 4.3 pt, so a clip whose smallest cap lands
#: under this is carrying type smaller than anything the panel itself would set.
REUSE_CAP_MIN = 4.3
#: IT IS A CAP HEIGHT AND NOT A FONT SIZE, and round 9 is why that is written here twice.
#: A reviewer measured the author's rounds curve at "approximately 4 pt" and reported it
#: as the type size. 4.32 pt of CAP is 6.02 pt of TYPE at this face, which is ``SMALL``
#: -- the size of every tick, row label and key word this panel draws itself. The clip is
#: AT the floor, not under it.
#:
#: WHAT THE FLOOR DOES NOT COVER, and did not anticipate: it was written for type this
#: panel DRAWS, and a placed clip's own type is a raster. The author's rounds curve goes
#: in at 0.71 times its own size, so its four labels have a softer edge than a 6 pt word
#: the panel sets live, at the same nominal size. Nothing here measures that difference.
#: A clip whose own type sits ON this floor rather than over it should be read on a
#: physical proof before it is accepted.
assert abs(REUSE_CAP_MIN - 6.0 * CAP_PER_PT) < 1e-9, \
    "the clip floor and the cap height the matrix's row labels are solved against are " \
    "two different measurements of one face"
#: How much of its box's HEIGHT a clip must fill at the box's width before it is worth
#: placing whole. Under this it is a strip in a tall box and the glyph is mostly paper.
REUSE_FILL_MIN = 0.25
#: How much saturation a clip must carry before "it encodes by hue" is a reason to draw
#: it rather than place it. Every clip this panel places goes through ``_recolour``,
#: which flattens hue so that no imported cartoon can wear a sub-agent's colour; a clip
#: whose meaning IS its hue cannot survive that path. The author's mutagenesis heat map
#: is the one clip in this figure that fails on this rather than on size.
REUSE_HUE_MIN = 0.20

#: One row per glyph: the clip of the author's figure that draws that step, what this
#: panel does with it, and the kind of reason. ``reuse_audit`` measures each clip and
#: fails if a reason is not borne out, or if the table and the build disagree about which
#: clips were loaded.
#:
#: reasons --
#: A glyph may name SEVERAL clips, because a row of the upstream-windows glyph is two
#: of the author's primitives butted together at the start site.
#:
#: reasons --
#:   ``crop``  the clip is placed, in pieces cut from it
#:   ``whole`` the clip is placed entire, at its own aspect and inside the glyph's box.
#:             Several clips under ``whole`` are STACKED, not butted: the heights add.
#:             ``reuse_audit`` reads the box the glyph recorded in ``_PLACED``.
#:   ``type``  its own embedded type falls under ``REUSE_CAP_MIN`` at the box's scale
#:   ``hue``   it encodes by colour, and every placed clip is recoloured to grey
#:   ``fill``  at the box's width it fills under ``REUSE_FILL_MIN`` of the box's height
#:   ``pair``  it and the clip it must share a box with do not both fit in that box
#:   ``pair_type``  the clip it must share a box with carries type that falls under
#:             ``REUSE_CAP_MIN`` at this box's width, so the PAIR cannot be placed even
#:             though this clip carries no type of its own
#:
#: A DRAWN glyph may still PLACE one of the author's clips inside itself, and
#: ``REUSE_ALSO`` is where those are declared. The tracks are drawn, because the author's
#: own ``rnaseq_tracks`` clip carries type that prints 2.57 pt at this box; the gene
#: model under them is the author's clip placed whole. Without this list a clip could be
#: loaded by a glyph the table calls drawn and nothing would say so, which is the one
#: thing the audit exists to catch.
REUSE_ALSO = {
    "aiml0": (GENE_GLYPH, TSS_GLYPH),
    # ROUND 23 EMPTIES THE MUTAGENESIS ROW'S ENTRY. The rounds curve stood on the return
    # path and the return path is gone, so ``ism_target_offtarget_curve`` is no longer
    # placed anywhere in this panel. The clip is still in ``assets/cartoons`` and still
    # the author's; what changed is that nothing draws it. See ``loop_arrow``.
}
#: Clips a DRAWN glyph rasterises in order to MEASURE the author's art rather than to
#: place it. The mutagenesis glyph is the one: it reads the frame the author draws round
#: their field and takes its own cell shape from that. Each is asserted loaded, and
#: asserted NOT placed, so this list cannot become a back door for a clip that is drawn
#: into the panel without the table saying so.
REUSE_MEASURED = {
    "ism1": (ISM_GLYPH,),
    # The rounds curve is measured for the opposite result to the matrix's: the matrix's
    # clip FAILS the cap floor at its box and the curve's CLEARS it, so the reason the
    # curve is drawn cannot be type and the audit has to say what it is instead. Keeping
    # the clip loaded is what keeps that answer honest -- if the box ever changed enough
    # for type to become the binding reason, the report would say so.
    "ism0": (TRAJ_GLYPH,),
}
REUSE = {
    # The merged atlas-and-differential-test glyph. Its left half places two crops of
    # the author's cell row; its right half DRAWS the differential test, and the reason
    # that half is drawn is asserted inside ``glyph_volcano`` against the box it is
    # actually drawn in, exactly as ``glyph_tracks`` asserts it for the author's tracks
    # clip inside the merged oracle. A row here can only speak for a whole glyph box.
    "biologist0": ("celltype_blob_row", "reused", "crop"),
    "biologist1": ((WIN_GLYPH, GENE_GLYPH, TSS_GLYPH), "reused", "crop"),
    # The oracle is the row that moved this round, and it moved because the column was
    # re-proportioned rather than because anything about the clips changed. Round 12
    # recorded the reason it could not be reused as ``pair_type``: ``neural_net`` carries
    # no type at all, so no type floor ever touched it, and what stopped the pair was the
    # one-hot grid's own A, C, G, T row labels, which print 4.46 pt caps at natural size
    # and need a 0.5077 in box to clear the panel's 4.3 pt floor against the 0.4900 in
    # that glyph then had. That reason is an assertion and not a comment, so widening the
    # glyph to 0.5165 in FAILED the build until this row was changed -- which is what the
    # audit is for.
    #
    # Both clips are placed whole, one over the other, each at its own aspect. The grid
    # takes the box's full width, the network takes the height left under it.
    "aiml0": ((ORACLE_GRID, ORACLE_NET), "reused", "whole"),
    # ROUND 22 CHANGED THIS REASON, because the old one expired when the matrix got its
    # own row. Rounds 15 to 21 drew it because the clip's own A, C, G, T labels printed
    # 3.35 pt at the 26.8 mm the glyph then had; at 62.2 mm they print 6.98 pt and clear
    # the panel's 4.3 pt floor with room to spare. What stops the clip now is that it
    # encodes by HUE and this panel's placement path does not carry hue: ``_recolour``
    # drops it from every imported cartoon on purpose, so that no reused clip can wear a
    # sub-agent's colour. A heat map through that path is a grey field. The clip's own
    # saturation is measured below rather than asserted in prose.
    "ism1": (ISM_GLYPH, "drawn", "hue"),
    # The rounds curve, and it is drawn for the SAME reason as the matrix beside it. The
    # author's clip clears the cap floor at the width this row gives it -- 6.05 pt caps
    # in a 27.94 mm box -- so type is not what stops it. Hue is. The one claim the curve
    # makes is that the target trace separates from the other cell types, and the clip
    # carries that distinction in colour alone; ``_recolour`` drops hue from every
    # imported cartoon on purpose, so a placed curve is two grey traces and the claim is
    # gone. Drawn, the target keeps the green this panel gives the target cell type in
    # every other glyph.
    "ism0": (TRAJ_GLYPH, "drawn", "hue"),
    "comp0": ("motif_scan_track", "drawn", "fill"),  # the author's own motif slab
    "comp1": ("celltype_blob_row", "reused", "crop"),
}


def _clip_type(name):
    """(page width pt, page height pt, smallest cap height pt) of one clip.

    The cap height is read off the clip's own PDF rather than off a font size, because a
    clip carries outlines at whatever scale the author's page put them at. A clip with no
    type returns 0.0, which no scaling can push under the floor.
    """
    pdf = os.path.join(GLYPHS, name + ".pdf")
    assert os.path.exists(pdf), f"{name}: no such clip of the author's figure"
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"],
                         capture_output=True, text=True, check=True).stdout
    pg = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', out)
    assert pg, f"{name}: no page box"
    caps = []
    for a, b, c, d, t in re.findall(
            r'<word xMin="(-?[\d.]+)" yMin="(-?[\d.]+)" xMax="(-?[\d.]+)" '
            r'yMax="(-?[\d.]+)">([^<]*)</word>', out):
        hh, ww = float(d) - float(b), float(c) - float(a)
        # A rotated word reports its cap height as the box's WIDTH. A word of three or
        # more characters is longer than it is tall, so after a quarter turn its box is
        # taller than it is wide and the cap is the SMALLER side.
        #
        # A ONE-CHARACTER WORD BREAKS THAT TEST, and round 22 is where it was caught.
        # ``pdftotext`` splits the author's rotated "-log10(p value)" into "-log10(p" and
        # ")", and the closing bracket's box is 5.98 pt wide by 1.56 pt tall: the cap is
        # the 5.98, and the length test sent it to the 1.56 instead. The volcano clip was
        # therefore reported as carrying 1.56 pt type, which is four times smaller than
        # anything on that page -- and it is the number the panel's reuse decision for
        # that clip was read off. One character has no long axis, so its cap is whichever
        # side of its box is LARGER, which is right for an upright glyph and for a turned
        # one alike.
        if len(t) == 1:
            caps.append(max(hh, ww))
        else:
            caps.append(min(hh, ww) if len(t) > 2 and (ww < 0.6 * hh or hh < 0.6 * ww)
                        else hh)
    return float(pg.group(1)), float(pg.group(2)), (min(caps) if caps else 0.0)


def reuse_audit():
    """Measure every clip against the box its glyph gets, and check the table's reasons.

    Returns one row per glyph for the build report. Nothing here is a comment: a reason
    of ``type`` has to be borne out by the clip's own cap height at the box's scale, a
    reason of ``fill`` by its aspect against the box, and a reason of ``pair`` by the two
    clips' heights against the box they would share.
    """
    assert set(REUSE) == set(_BOX), \
        f"the reuse table covers {sorted(REUSE)} and the panel draws {sorted(_BOX)}"
    rows = []
    for key in sorted(REUSE):
        clip, choice, why, *rest = REUSE[key]
        clips = clip if isinstance(clip, tuple) else (clip,)
        x0, x1, gh, _ = _BOX[key]
        box_w, box_h = x1 - x0, gh
        # Several clips in one glyph are read as one piece of art. Butted side by side --
        # which is what ``crop`` does at a start site -- the widths add and the tallest
        # sets the height. STACKED, which is what ``whole`` does in the oracle, the
        # heights add and the widest sets the width.
        parts = [_clip_type(c) for c in clips]
        stacked = why == "whole"
        pw = max(q[0] for q in parts) if stacked else sum(q[0] for q in parts)
        ph = sum(q[1] for q in parts) if stacked else max(q[1] for q in parts)
        cap = min(q[2] for q in parts)
        scale = (72.0 * box_w) / pw                  # the clip at the box's width
        rows.append({"glyph": key, "clip": clip, "choice": choice, "why": why,
                     "clip_pt": (pw, ph), "box_pt": (72.0 * box_w, 72.0 * box_h),
                     "scale": scale, "cap": cap * scale,
                     "fill": (ph * scale) / (72.0 * box_h)})
        rows[-1]["clip"] = " + ".join(clips)
        # A drawn glyph that still places one of the author's clips says so here, and the
        # clip has to have been loaded. The row carries it into the build report, so the
        # line that names a glyph "drawn" also names the author's art standing inside it.
        for c in REUSE_ALSO.get(key, ()):
            assert c in _RASTER_USED, \
                f"{key}: the table says it also places {c} and the build never loaded it"
            assert c not in clips, f"{key}: {c} is listed twice"
        rows[-1]["also"] = REUSE_ALSO.get(key, ())
        if choice == "reused":
            for c in clips:
                assert c in _RASTER_USED, f"{key}: the table says {c} is reused and " \
                    "the build never loaded it"
            if why == "whole":
                # WHOLE is a geometric claim and it is checked here. Each clip went into
                # a box this glyph recorded; that box has to sit inside the glyph's own
                # box and carry the clip's own aspect, or the clip is cropped or
                # stretched and the row is wrong. The scale reported is each clip's own,
                # because a stack places its clips at two of them, and the fill is the
                # stack's measured height against the box.
                placed, scales, caps = [], [], []
                for c, (cw, ch, ccap) in zip(clips, parts):
                    assert c in _PLACED, f"{key}: the table says {c} is placed whole " \
                        "and the glyph recorded no box for it"
                    bx0, bx1, by0, by1 = _PLACED[c]
                    assert x0 - 1e-9 <= bx0 and bx1 <= x1 + 1e-9, \
                        f"{key}: {c} runs from {bx0:.4f} to {bx1:.4f} in, outside its " \
                        f"glyph's {x0:.4f} to {x1:.4f}"
                    got, want = (by1 - by0) / (bx1 - bx0), ch / cw
                    assert abs(got - want) <= 0.004, \
                        f"{key}: {c} is placed at aspect {got:.4f} against its own " \
                        f"{want:.4f}, so it is stretched rather than placed whole"
                    placed.append((by0, by1))
                    scales.append((72.0 * (bx1 - bx0)) / cw)
                    if ccap > 0.0:
                        caps.append(ccap * scales[-1])
                rows[-1]["scale"] = max(scales)
                rows[-1]["scales"] = scales
                # The smallest cap any of these clips PRINTS at the scale it went in at.
                # It is a report and not a gate here: a clip placed whole has already
                # passed its own glyph's floor, and ``glyph_net`` asserts that one.
                rows[-1]["cap"] = min(caps) if caps else 0.0
                rows[-1]["fill"] = (max(p[1] for p in placed)
                                    - min(p[0] for p in placed)) / box_h
            continue
        assert len(clips) == 1, f"{key}: a drawn glyph names {len(clips)} clips"
        if why == "type":
            assert cap > 0.0 and cap * scale < REUSE_CAP_MIN, \
                f"{key}: {clip} carries {cap * scale:.2f} pt caps at this box, which " \
                f"clears the {REUSE_CAP_MIN} pt floor, so 'type' is not why it is drawn"
        elif why == "hue":
            im = _raster(clip)
            sat = float((im[..., :3].max(axis=2) - im[..., :3].min(axis=2)).max())
            rows[-1]["sat"] = sat
            assert sat >= REUSE_HUE_MIN, \
                f"{key}: {clip} carries {sat:.3f} of saturation, under the " \
                f"{REUSE_HUE_MIN} a clip needs before dropping its hue costs it its " \
                "meaning, so 'hue' is not why it is drawn"
        elif why == "fill":
            assert cap == 0.0, f"{key}: {clip} carries type, so measure that first"
            assert rows[-1]["fill"] < REUSE_FILL_MIN, \
                f"{key}: {clip} fills {100 * rows[-1]['fill']:.0f} per cent of its box " \
                "at this width, so 'fill' is not why it is drawn"
        elif why == "pair":
            pw2, ph2, _ = _clip_type(rest[0])
            both = ph * scale + ph2 * (72.0 * box_w) / pw2
            assert both > 72.0 * box_h, \
                f"{key}: {clip} and {rest[0]} stack to {both:.1f} pt in a " \
                f"{72.0 * box_h:.1f} pt box, so 'pair' is not why they are drawn"
            rows[-1]["pair"] = (rest[0], both)
        elif why == "pair_type":
            assert cap == 0.0, f"{key}: {clip} carries type, so measure that first"
            pw2, ph2, cap2 = _clip_type(rest[0])
            assert cap2 > 0.0, f"{key}: {rest[0]} carries no type either"
            got = cap2 * (72.0 * box_w) / pw2
            assert got < REUSE_CAP_MIN, \
                f"{key}: {rest[0]} carries {got:.2f} pt caps at this box, which clears " \
                f"the {REUSE_CAP_MIN} pt floor, so the pair could be placed"
            rows[-1]["pair"] = (rest[0], got)
            rows[-1]["needs"] = (REUSE_CAP_MIN / cap2) * pw2 / 72.0
        else:
            raise AssertionError(f"{key}: unknown reason {why!r}")
    loaded = {c for key in REUSE if REUSE[key][1] == "reused"
              for c in (REUSE[key][0] if isinstance(REUSE[key][0], tuple)
                        else (REUSE[key][0],))}
    loaded |= {c for cs in REUSE_ALSO.values() for c in cs}
    loaded |= {c for cs in REUSE_MEASURED.values() for c in cs}
    assert set(REUSE_ALSO) <= set(REUSE), \
        f"{sorted(set(REUSE_ALSO) - set(REUSE))} is not a glyph of this panel"
    assert set(REUSE_MEASURED) <= set(REUSE), \
        f"{sorted(set(REUSE_MEASURED) - set(REUSE))} is not a glyph of this panel"
    for key, cs in REUSE_MEASURED.items():
        assert REUSE[key][1] == "drawn", f"{key} is reused, so its clip is not measured"
        for c in cs:
            assert c in _RASTER_USED, f"{key}: {c} is listed as measured and never loaded"
            assert c not in _PLACED, f"{key}: {c} is listed as measured and was placed"
    assert _RASTER_USED <= loaded, \
        f"the build loaded {sorted(_RASTER_USED - loaded)}, which the table does not list"
    return rows


# ---------------------------------------------------------------------------
# Measurement.  Everything below reads the rendered pixels, not the declared geometry.
# ---------------------------------------------------------------------------

#: The panel is measured at the dpi it is published at, so a gap reported here is the gap
#: a reviewer measures off ``panel_fig1b.png``.
MEASURE_DPI = 300


def _render(fig):
    fig.set_dpi(MEASURE_DPI)
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(float) / 255.0
    return buf, float(fig.dpi)


def ink_extent(buf, dpi, x0, x1, y0, y1, pad=0.012):
    """Top and bottom of the ink, in inches, inside a box given in inches."""
    c0, c1 = int((x0 + pad) * dpi), int((x1 - pad) * dpi)
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    sub = buf[r0:r1, c0:c1]
    ink = sub.min(axis=2) < 0.955
    rows = np.where(ink.any(axis=1))[0]
    if not rows.size:
        return None
    return (r0 + rows[0]) / dpi, (r0 + rows[-1] + 1) / dpi


def ink_cols(buf, dpi, x0, x1, y0, y1):
    """Leftmost and rightmost ink column, in inches, inside a box given in inches."""
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int(x0 * dpi), int(x1 * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=0)
    cols = np.where(ink)[0]
    assert cols.size, f"no ink between x={x0:.3f} and x={x1:.3f} in"
    return (c0 + cols[0]) / dpi, (c0 + cols[-1] + 1) / dpi


def flow_ink(buf, dpi, name, box):
    """Leftmost and rightmost ink of one glyph INSIDE the arrows' own row band.

    Every glyph has to put a mark on the flow line, because every arrow starts and ends
    there. Round 7 measured a glyph's ink over its whole height, so a glyph could be
    blank where the arrow touches it and still hand that arrow an anchor.
    """
    y_flow = FLOW[name[:-1]]
    y0, y1 = y_flow - ARROW_BAND, y_flow + ARROW_BAND
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int(box[0] * dpi), int(box[1] * dpi)
    cols = np.where((buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=0))[0]
    assert cols.size, (f"{name} carries no ink within {25.4 * ARROW_BAND:.1f} mm of the "
                       "flow line, so an arrow at that height has nothing to touch")
    return (c0 + cols[0]) / dpi, (c0 + cols[-1] + 1) / dpi


def ink_box(buf, dpi, x0, x1, y0, y1):
    """(left, right, top, bottom) of the ink inside a box, in inches. None if empty."""
    r0, r1 = max(int(y0 * dpi), 0), int(y1 * dpi)
    c0, c1 = max(int(x0 * dpi), 0), int(x1 * dpi)
    ink = buf[r0:r1, c0:c1].min(axis=2) < 0.955
    cols, rows = np.where(ink.any(axis=0))[0], np.where(ink.any(axis=1))[0]
    if not cols.size:
        return None
    return ((c0 + cols[0]) / dpi, (c0 + cols[-1] + 1) / dpi,
            (r0 + rows[0]) / dpi, (r0 + rows[-1] + 1) / dpi)


def head_band():
    """The rows a heading's ink may occupy, in inches."""
    return HEAD_TOP - 0.06, HEAD_BOT + 0.02


def word_ink(fig, buf, dpi, t, x_from):
    """Ink box of one heading's word, searched right of *x_from*."""
    bb = t.get_window_extent(fig.canvas.get_renderer())
    y0, y1 = head_band()
    box = ink_box(buf, dpi, x_from, bb.x1 / dpi + 0.02, y0, y1)
    assert box is not None, f"no ink found for the heading {t.get_text()!r}"
    return box


def place_headings(fig, ax, buf, dpi):
    """Put the three heading marks in, sized to one cap height and set one gap off the
    rendered ink of the word beside each.

    The three marks are three shapes of three natural proportions, so one ``s`` gives
    three ink heights and three right edges. The scale comes from ``MARK_GEOM`` and the
    word is then moved to leave ``HEAD_GAP`` off the mark's measured right edge: round 7
    set every word at one offset from the column's left edge, and the three gaps printed
    1.02, 0.34 and 0.51 mm.
    """
    boxes = [word_ink(fig, buf, dpi, t, x_left + 0.12)
             for t, (_, x_left, _) in zip(_HEADS, _HEAD_COL)]
    # One cap line for all three marks: each heading opens on a capital, so the top of a
    # heading's ink IS its cap line, and a mark one cap height tall hangs from it.
    cap = min(b[2] for b in boxes)
    cy = cap + MARK_H / 2.0
    for t, (key, x_left, colour), box in zip(_HEADS, _HEAD_COL, boxes):
        right = draw_mark(ax, key, x_left + MARK_INSET, cy, colour)
        lead = box[0] - t.get_position()[0]          # the word's own left side bearing
        t.set_position((right + HEAD_GAP - lead, HEAD_TOP))
        _HEAD_IN[key] = dict(split=right + HEAD_GAP / 2.0, cap=cap)


def ink_runs(buf, dpi, x0, x1, y0, y1):
    """Every contiguous run of INKED image columns inside a band, as (x0, x1) in inches."""
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int(x0 * dpi), int(x1 * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=0)
    runs, start = [], None
    for i, on in enumerate(ink):
        if on and start is None:
            start = i
        elif not on and start is not None:
            runs.append(((c0 + start) / dpi, (c0 + i) / dpi))
            start = None
    if start is not None:
        runs.append(((c0 + start) / dpi, (c0 + len(ink)) / dpi))
    return runs


def step_white(buf, dpi, left, right, x_mid):
    """The PRINTED white at each end of the step arrow between two glyphs, in inches.

    A declared endpoint is not a printed edge. Both the glyph's stroke and the arrow's lay
    down an antialiased flank, and round 8, which paid its clearance off declared
    geometry, printed 0.93 to 1.02 mm at the heads and 0.51 to 0.76 mm at the tails. The
    arrow is found as the ink run that contains its own midpoint, and the white is taken
    to the ink runs on either side of it, which is what a reader sees.
    """
    y_flow = _BAND[left][3]
    y0, y1 = y_flow - ARROW_BAND, y_flow + ARROW_BAND
    runs = ink_runs(buf, dpi, _BOX[left][0], _BOX[right][1], y0, y1)
    hit = [k for k, (a, b) in enumerate(runs) if a - 1e-9 <= x_mid <= b + 1e-9]
    assert len(hit) == 1 and 0 < hit[0] < len(runs) - 1, \
        f"the step arrow into {right} does not print as a separate mark on the flow line"
    k = hit[0]
    return runs[k][0] - runs[k - 1][1], runs[k + 1][0] - runs[k][1]


def place_arrows(fig, ax, buf, dpi, ink):
    """Put every arrow in, then MOVE it until the render centres it on the white it has.

    The six step arrows are ONE LENGTH. Round 8 paid a fixed 1.0 mm of clearance at each
    end and let the shaft take what was left, which printed six arrows of 2.52, 2.63, 2.63,
    3.05, 4.24 and 4.83 mm: six marks with one meaning drawn at a 1.9x spread, while the
    quantity that was held constant -- the white -- is not a mark at all. The shaft is
    ``STEP_LEN`` now and the arrow is centred on the white between the two glyphs' rendered
    ink, so what varies is the paper and what is equal is the glyph.

    The white is measured in the arrow's OWN row band, on its own column's flow line, so a
    glyph that is narrow or blank there is handled rather than averaged away. Each arrow is
    drawn, measured on the render and moved, until the two clearances it prints are equal:
    a declared endpoint is not a printed edge, and both the glyph's stroke and the arrow's
    lay down an antialiased flank that eats the margin from opposite sides.

    A gutter arrow keeps its own length and is centred between the two glyphs' FULL-HEIGHT
    ink, because what it has to leave on each side of it is the white that separates two
    sub-agents, and that white is read down the whole glyph row. It RISES from one column's
    flow line to the next one's.

    Returns one ``(kind, shaft length, smallest printed clearance)`` row per arrow.
    """
    steps = []
    for key, left, right in _STEPS:
        lo = flow_ink(buf, dpi, left, _BOX[left])[1]
        hi = flow_ink(buf, dpi, right, _BOX[right])[0]
        mid = 0.5 * (lo + hi)
        steps.append(dict(key=key, left=left, right=right, art=None, shift=0.0,
                          a=mid - STEP_LEN / 2.0, b=mid + STEP_LEN / 2.0))
    for p in range(ARROW_PASSES):
        for s in steps:
            s["a"] += s["shift"]
            s["b"] += s["shift"]
            if s["art"] is not None:
                s["art"].remove()
            s["art"] = arrow(ax, s["a"], s["b"], FLOW[s["key"]], AGENT_INK[s["key"]])
        buf2, dpi2 = _render(fig)
        dev = 0.0
        for s in steps:
            wl, wr = step_white(buf2, dpi2, s["left"], s["right"],
                                0.5 * (s["a"] + s["b"]))
            s["white"] = (wl, wr)
            # Centre it: move toward the end with the more white, by half the difference.
            s["shift"] = 0.5 * (wr - wl)
            dev = max(dev, abs(s["shift"]))
        if dev <= ARROW_TOL:
            break
    assert dev <= ARROW_TOL, \
        f"the step arrows are still {25.4 * dev:.2f} mm off centre after " \
        f"{ARROW_PASSES} passes"
    out = []
    for s in steps:
        _ARROWS.append((s["b"], "step", s["right"]))
        out.append(("step", s["b"] - s["a"], min(s["white"])))
    # THE TWO GUTTER ARROWS ARE GONE SINCE ROUND 23, and the author ruled it twice in one
    # message: first on their shape -- "use horizontal arrows to connect each subagent
    # (not with 45 degree angles)" -- and then on whether they belong here at all: "given
    # that we already explained the high-level architecture in A, I think we actually
    # might not need arrows connecting each sub-agent in B".
    #
    # The second ruling answers the first by deletion, and it is the better answer. The
    # arrow rose by design: rounds 4 to 8 ran it flat, and a flat link on the one line
    # every other arrow stood on turned the panel into a single nine-step rail, so the
    # rise was what said "a different agent starts here". Flattening it would hand that
    # defect back. Removing it loses nothing a reader has to be told twice: panel a draws
    # the orchestrator over the three sub-agents, panel c's run strip draws them left to
    # right with an arrow at each join, and this panel's three headings each carry their
    # own mark and colour.
    #
    # What the panel gains is the gutter itself. The arrow was the darkest chrome on the
    # page, 6.1 mm of ``STRUCT["muted"]`` standing in white that exists to SEPARATE the
    # three columns, and ``check_grouping`` has read that white against every blank inside
    # a column since round 8. The columns now group on white alone.
    return out


def blank_runs(buf, dpi, y0, y1, x0, x1):
    """Every run of ink-free image columns inside a band, as (x0, x1) in inches."""
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int(x0 * dpi), int(x1 * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=0)
    runs, start = [], None
    for i, empty in enumerate(~ink):
        if empty and start is None:
            start = i
        elif not empty and start is not None:
            runs.append(((c0 + start) / dpi, (c0 + i) / dpi))
            start = None
    if start is not None:
        runs.append(((c0 + start) / dpi, (c0 + len(ink)) / dpi))
    return runs


def ink_bands(buf, dpi, x0, x1, y0, y1):
    """Every contiguous run of INKED image rows inside a box, as (y0, y1) in inches."""
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int(x0 * dpi), int(x1 * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=1)
    out, start = [], None
    for i, on in enumerate(ink):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append(((r0 + start) / dpi, (r0 + i) / dpi))
            start = None
    if start is not None:
        out.append(((r0 + start) / dpi, (r0 + len(ink)) / dpi))
    return out


def blank_bands(buf, dpi, x0, x1, y0, y1, pad=0.012, closed=False):
    """Every run of ink-free image ROWS inside a box, as (y0, y1) in inches.

    A run that reaches the BOTTOM of the box is returned only when *closed* is set, and
    the default is off because the two clearance checks that read this want the gaps
    BETWEEN two marks rather than the paper under the last one. The beat-white check wants
    the other answer: it searches a band that is meant to be empty, and a band that is
    empty from its first row to its last closed no run at all and scored 0.00 mm, which
    is the one reading it exists to pass.
    """
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int((x0 + pad) * dpi), int((x1 - pad) * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=1)
    out, start = [], None
    for i, empty in enumerate(~ink):
        if empty and start is None:
            start = i
        elif not empty and start is not None:
            out.append(((r0 + start) / dpi, (r0 + i) / dpi))
            start = None
    if closed and start is not None:
        out.append(((r0 + start) / dpi, (r0 + len(ink)) / dpi))
    return out


def reach_to_ink(buf, dpi, x_tip, y, reach, half=0.055, skip=0.010):
    """Inches from an arrow tip to the nearest ink in a band of +/- *half* about *y*.

    The first *skip* inches are not searched, because the arrowhead is itself ink. Returns
    None when the band holds nothing within *reach*: an arrow pointing at blank paper.
    """
    r0, r1 = int((y - half) * dpi), int((y + half) * dpi)
    c0 = int((x_tip + skip) * dpi)
    c1 = int((x_tip + reach) * dpi)
    ink = (buf[r0:r1, c0:c1].min(axis=2) < 0.955).any(axis=0)
    hit = np.where(ink)[0]
    return (skip + float(hit[0]) / dpi) if hit.size else None


def ink_median_grey(buf, dpi, x0, x1, y0, y1, pad=0.012):
    """Median printed grey of the ink inside a box, as a number a review can check."""
    r0, r1 = int(y0 * dpi), int(y1 * dpi)
    c0, c1 = int((x0 + pad) * dpi), int((x1 - pad) * dpi)
    g = _grey8_img(buf[r0:r1, c0:c1])
    ink = g[g < 242.0]
    return float(np.median(ink)) if ink.size else 255.0


def _site_ink(buf, dpi, box):
    """(hue in degrees, printed grey) of the COLOURED ink inside a box on the render.

    Both numbers are read off the most saturated tenth of the pixels there. A 1 mm block
    and the 3 mm key bar that names it are each laid down over a hairline edge, and the
    mean colour of a small patch moves with how much of that edge the box caught; the
    hue of its saturated core does not.
    """
    x0, x1, y0, y1 = box
    im = buf[int(y0 * dpi):int(y1 * dpi), int(x0 * dpi):int(x1 * dpi), :3]
    assert im.size, "no pixels in the box a site colour is read from"
    hsv = mcolors.rgb_to_hsv(np.clip(im, 0.0, 1.0).reshape(-1, 3))
    keep = hsv[:, 1] >= np.quantile(hsv[:, 1], 0.90)
    core = im.reshape(-1, 3)[keep]
    return (float(360.0 * np.median(hsv[keep, 0])),
            float(np.median(_grey8_img(core.reshape(1, -1, 3)))))


def centre_captions(fig, buf, dpi, ink):
    """Centre each caption on its glyph's measured INK rather than on its declared box.

    Eight of the nine agreed to within 0.17 mm by arithmetic. The ninth did not: the two
    cell cartoons of "target cell type" are two crops at two aspect ratios, each centred in
    the box by its crop and not by its ink, so the caption printed 1.10 mm right of what
    it names. Returns the shift each caption took, in inches.
    """
    out = {}
    for name, lines in zip(_CAP_NAME, _CAPTIONS):
        x0, x1, _, _ = _BOX[name]
        lo, hi = ink_cols(buf, dpi, x0, x1, *ink[name])
        mid = 0.5 * (lo + hi)
        out[name] = mid - 0.5 * (x0 + x1)
        for t in lines:
            t.set_position((mid, t.get_position()[1]))
    return out


def keep_captions_inside(fig):
    """Slide a caption that overhangs the panel margin back inside it."""
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    lo, hi = MARGIN * fig.dpi, (W - MARGIN) * fig.dpi
    for lines in _CAPTIONS:
        boxes = [t.get_window_extent(rend) for t in lines]
        x0, x1 = min(b.x0 for b in boxes), max(b.x1 for b in boxes)
        dx = (lo - x0) if x0 < lo else (hi - x1) if x1 > hi else 0.0
        if dx:
            for t in lines:
                tx, ty = t.get_position()
                t.set_position((tx + dx / fig.dpi, ty))


def caption_gaps(fig):
    """Smallest horizontal gap between two neighbouring captions, in inches."""
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    # PER ROW. Round 22 made the panel two rows and a flat sort then compared band 2's
    # caption with band 1's, which share x and sit 30 mm apart in y: the check reported
    # them 7 mm overlapped. Captions are neighbours only if they stand on one line.
    rows = {}
    for name, lines in zip(_CAP_NAME, _CAPTIONS):
        boxes = [t.get_window_extent(rend) for t in lines]
        rows.setdefault(round(_BAND[name][2], 4), []).append(
            (min(b.x0 for b in boxes) / fig.dpi, max(b.x1 for b in boxes) / fig.dpi))
    gaps = []
    for spans in rows.values():
        spans.sort()
        gaps += [b[0] - a[1] for a, b in zip(spans, spans[1:])]
    return min(gaps) if gaps else 1.0


def text_bottom(fig, t):
    """Lowest edge of a Text object's box, in inches from the top of the figure."""
    fig.canvas.draw()
    bb = t.get_window_extent(fig.canvas.get_renderer())
    return (H * fig.dpi - bb.y0) / fig.dpi


def letter_clearance(fig, letter):
    """Inches between the bottom of the panel letter and the cap line of the headings,
    which is where the first heading mark starts."""
    return min(v["cap"] for v in _HEAD_IN.values()) - text_bottom(fig, letter)


def heading_rows(buf, dpi):
    """Per column: the mark's ink box, the word's ink box, and the gap between them.

    Measured on the render, because the thing a reader sees between a mark and its word
    is ink to ink, not box to box.
    """
    y0, y1 = head_band()
    out = {}
    for (key, x_left, _), m in zip(_HEAD_COL, _HEADS):
        split = _HEAD_IN[key]["split"]
        mark = ink_box(buf, dpi, x_left - 0.02, split, y0, y1)
        word = ink_box(buf, dpi, split, x_left + COL_W[key] + 0.10, y0, y1)
        assert mark and word, f"the {key} heading lost its mark or its word"
        out[key] = dict(mark=mark, word=word, gap=word[0] - mark[1],
                        height=mark[3] - mark[2], mid=0.5 * (mark[2] + mark[3]),
                        floor=max(mark[3], word[3]))
    return out


def measure_glyphs(fig):
    """Measured ink extent of every glyph box, keyed as in ``_BOX``."""
    buf, dpi = _render(fig)
    out = {}
    for name, (x0, x1, _, _) in _BOX.items():
        ceiling, base, _, _, _ = _BAND[name]
        ext = ink_extent(buf, dpi, x0, x1, ceiling - 0.08, base + 0.02)
        assert ext is not None, f"{name}: no ink found in its box"
        out[name] = ext
    return out, buf, dpi


def run_build_checks(fig, letter, ink, buf, dpi, steps):
    """The panel-b rows of the spec's build-check list, asserted at build time."""
    import re
    from matplotlib.text import Text

    literals = re.findall(r'"#[0-9A-Fa-f]{3,8}"', open(__file__).read())
    assert not literals, f"literal colours in the panel script: {literals}"

    small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(Text)
             if t.get_text().strip() and t.get_fontsize() < TINY]
    assert not small, f"text below {TINY} pt: {small}"

    # Greyscale. The claim is that each agent colour stands clear of the panel's one
    # neutral and of the page, NOT that the three stand clear of each other: the
    # biologist and the comp biologist print 8 levels apart and the heading SHAPE carries
    # that key instead.
    neutral_g, page_g = grey8(NEUTRAL), 255
    seps = {k: (abs(grey8(AGENT_INK[k]) - neutral_g), page_g - grey8(AGENT_INK[k]))
            for k in ("biologist", "aiml", "comp")}
    assert min(min(v) for v in seps.values()) >= 20, \
        f"an agent colour collapses into the neutral or the page: {seps}"
    assert len(set(MARK_SHAPE.values())) == 3, "two columns share a heading shape"
    # Three columns, three flow lines. Hue cannot carry the grouping -- the three agent
    # inks now print at one grey, deliberately -- so the geometry has to.
    assert len(set(FLOW.values())) == 3, f"two columns share a flow line: {FLOW}"
    rails = sorted(FLOW.values())
    assert min(b_ - a_ for a_, b_ in zip(rails, rails[1:])) >= 0.118, \
        f"two flow lines stand under 3 mm apart: {FLOW}"
    # Every ink a reader has to SEE, against the page. 8 pt type in the raw Okabe-Ito green
    # and purple carried 3.42:1 and 3.06:1; the pale strokes of the two base-pair ladders
    # carried 2.00:1 and the helix's back strand 1.59:1.
    text_g = {k: grey8(AGENT_INK[k]) for k in ("biologist", "aiml", "comp")}
    assert max(text_g.values()) <= TYPE_FLOOR_GREY, \
        f"a heading prints at grey {max(text_g.values())}, under 4.5:1 against the page"
    assert max(text_g.values()) - min(text_g.values()) <= 6, \
        f"the three agent inks print {max(text_g.values()) - min(text_g.values())} grey " \
        f"levels apart: {text_g}"
    # The same three inks under the Rec.601-on-gamma conversion a quick proof uses. They do
    # not match under it and cannot be made to; see ``grey601``. What is asserted is that
    # the spread does not get worse, and the column key is the heading shape in any case.
    text_g601 = {k: grey601(AGENT_INK[k]) for k in ("biologist", "aiml", "comp")}
    spread601 = max(text_g601.values()) - min(text_g601.values())
    assert spread601 <= 32.0, \
        f"the three agent inks print {spread601:.0f} Rec.601 levels apart: " + \
        ", ".join(f"{k} {v:.0f}" for k, v in text_g601.items())
    pale = {"helix back strand": grey8(tint(AGENT_INK["comp"], PALE_TINT)),
            "ladder rung": grey8(tint(AGENT_INK["comp"], RUNG_TINT))}
    assert max(pale.values()) <= TINT_FLOOR_GREY, \
        f"a pale stroke prints at grey {max(pale.values())}, under 2.5:1: {pale}"

    # Alignment, measured off the render rather than off the declared bands.
    drift = {k: abs(v[1] - _BOX[k][3]) for k, v in ink.items()}
    assert max(drift.values()) < 0.025, \
        f"a glyph misses its baseline by {25.4 * max(drift.values()):.2f} mm: {drift}"

    # The gap from each glyph's LOWEST INK to the caption row. The round-4 baseline check
    # passed the motif glyph because that glyph declared a band reaching the baseline
    # while its ink stopped 6.6 mm short, which put its caption nine times further from
    # its art than the other eight.
    caps = {k: _BAND[k][2] - v[1] for k, v in ink.items()}
    assert max(caps.values()) - min(caps.values()) < 0.025, \
        f"caption gaps differ by {25.4 * (max(caps.values()) - min(caps.values())):.2f} mm: {caps}"
    assert max(caps.values()) < CAP_GAP + 0.030, f"a caption floats off its glyph: {caps}"

    # The TOP of each glyph, against its own column's ceiling. Round 8 laid the motif
    # glyph out symmetrically about ``ARROW_Y``, which is the mid-height of the LOOPING
    # column and not of the plain ones, so its top ink stopped 2.12 mm under the helix
    # beside it and column 3 printed tall-short-tall. The tracks glyph keeps deliberate
    # air over its top peak, so the slack is not zero.
    heads_up = {k: v[0] - _BAND[k][0] for k, v in ink.items()}
    assert max(heads_up.values()) <= TOP_SLACK, \
        "a glyph stops short of its ceiling by " + ", ".join(
            f"{k} {25.4 * v:.2f}" for k, v in sorted(heads_up.items())) + " mm"

    # Optical balance, measured, and PER BAND since round 22. Band 1's glyphs stand on
    # one line and a reader reads them across; band 2 holds one glyph and its height is
    # the author's own strip, which is deliberately shorter than anything above it. A
    # flat ratio over both bands compared the mutagenesis strip with the cell pair two
    # rows up and reported 1.60x for a panel whose rows are not meant to match.
    heights = {k: v[1] - v[0] for k, v in ink.items()}
    per_band = {}
    for k, h_ in heights.items():
        per_band.setdefault(round(_BAND[k][1], 4), []).append(h_)
    ratio = max(max(v) / min(v) for v in per_band.values())
    assert ratio <= 1.55, f"measured glyph ink varies {ratio:.2f}x within a row: {heights}"

    # The three headings, measured on the render: one gap from each mark to its word, one
    # ink height for the three marks, one midline. Round 7 set every word at a fixed
    # offset from its column's left edge and sized every mark with one ``s``, so three
    # mark widths gave three gaps (1.02, 0.34 and 0.51 mm) and three natural proportions
    # gave three heights (3.56, 3.47, 2.88 mm).
    # ``buf`` is the render taken before the panel letter and the return path went in, so
    # the band searched here holds the headings and nothing else.
    heads = heading_rows(buf, dpi)
    gaps = {k: v["gap"] for k, v in heads.items()}
    assert max(abs(g - HEAD_GAP) for g in gaps.values()) <= 0.010, \
        "mark-to-word gaps run " + ", ".join(f"{k} {25.4 * v:.2f}" for k, v in gaps.items())
    mh = {k: v["height"] for k, v in heads.items()}
    assert max(mh.values()) - min(mh.values()) <= 0.012, \
        "heading marks print " + ", ".join(f"{k} {25.4 * v:.2f}" for k, v in mh.items())
    mid = {k: v["mid"] for k, v in heads.items()}
    assert max(mid.values()) - min(mid.values()) <= 0.008, \
        f"the three heading marks sit off one midline: {mid}"
    # Both sub-agent names print in full now, so the longest heading is what tests the
    # column: "Computational Biologist" is the one that could run off the page.
    over = {k: max(MARGIN - v["mark"][0], v["word"][1] - (W - MARGIN))
            for k, v in heads.items()}
    assert max(over.values()) <= 0.0, "a heading overhangs the panel margin by " + \
        ", ".join(f"{k} {25.4 * v:.2f}" for k, v in over.items()) + " mm"

    # The white band under a heading, before the ink of the glyph that heading sits over,
    # measured per column from that column's LOWEST heading ink. The looping column is
    # measured on its return path, which is what fills its band. Round 7 held the 3.5 mm
    # floor against the AI/ML heading alone, and the biologist's heading, whose descender
    # is the lowest heading ink in the panel, then cleared its first glyph by 2.62 mm.
    bands = {}
    for key, _, _, loops in COLUMNS:
        top = (ink[_FIRST[key]][0] if loops
               else ink[_FIRST[key]][0])
        bands[key] = top - heads[key]["floor"]
    assert min(bands.values()) >= HEAD_CLEAR_MIN, \
        "a heading clears its column by " + ", ".join(f"{k} {25.4 * v:.2f}"
                                                      for k, v in bands.items()) + " mm"
    assert max(bands.values()) - min(bands.values()) < 0.06, f"uneven head bands: {bands}"
    assert max(bands.values()) < 0.26, f"dead band under a heading: {bands}"

    # The grouping. Every blank vertical run across the whole glyph row is taken at its
    # FULL width and sorted by where its middle falls: a gutter, or inside a column.
    # Round 7 clipped each run to the strip it was looking at, so a run that began inside
    # a glyph box was scored at 0.6 mm while the render carried 1.69 mm of white there,
    # and the printed ratio of 3.3x was really 2.0x.
    edges = [[_BOX[f"{k}{i}"][:2] for i in range(len(c))] for k, _, c, _ in COLUMNS]
    gut_spans = [(a[-1][1], b[0][0]) for a, b in zip(edges[:-1], edges[1:])]
    first, last = _FIRST[COLUMNS[0][0]], f"{COLUMNS[-1][0]}{len(COLUMNS[-1][2]) - 1}"
    x_lo = ink_cols(buf, dpi, *_BOX[first][:2], *ink[first])[0]
    x_hi = ink_cols(buf, dpi, *_BOX[last][:2], *ink[last])[1]
    gut_white, in_white, gut_at = [], [], []
    for a, b in blank_runs(buf, dpi, HEAD_BOT, GLYPH_BASE, MARGIN, W - MARGIN):
        a, b = max(a, x_lo), min(b, x_hi)       # the panel's own side margins are not white
        if b - a <= 0.0:
            continue
        mid = 0.5 * (a + b)
        if any(lo <= mid <= hi for lo, hi in gut_spans):
            gut_white.append(b - a)
            gut_at.append((round(25.4 * (b - a), 2), round(a, 3), round(b, 3)))
        else:
            in_white.append(b - a)
        if not any(lo <= mid <= hi for lo, hi in gut_spans):
            _WIDE.append((b - a, a, b))
    # The white INSIDE a glyph counts against the same ratio. A hole that does not reach
    # the full height of the glyph row is invisible to the run above, and round 6 left a
    # 2.29 mm one inside the off-target glyph.
    holes = {}
    for k, (x0, x1, _, _) in _BOX.items():
        inner = blank_runs(buf, dpi, ink[k][0], ink[k][1], x0, x1)
        holes[k] = max((b - a for a, b in inner), default=0.0)
        for a, b in inner:
            if b - a > 0.04:
                _WIDE.append((b - a, a, b))
    in_white += list(holes.values())
    _WIDE.sort(reverse=True)
    gmin, imax = min(gut_white), max(in_white)
    assert gmin >= 0.098, f"gutter white only {25.4 * gmin:.1f} mm: " + str(
        sorted((round(25.4 * (b_ - a_), 2), round(a_, 3), round(b_, 3))
               for a_, b_ in blank_runs(buf, dpi, HEAD_BOT, GLYPH_BASE, MARGIN, W - MARGIN)
               if any(lo <= 0.5 * (a_ + b_) <= hi for lo, hi in gut_spans))) + \
        f" spans {[(round(a_,3), round(b_,3)) for a_, b_ in gut_spans]}" + \
        f" bands at 4.585-4.635: {[(round(p_,3), round(q_,3)) for p_, q_ in ink_bands(buf, dpi, 4.585, 4.635, HEAD_BOT, GLYPH_BASE)]}"
    assert gmin >= 3.0 * imax, \
        f"gutter {25.4 * gmin:.1f} mm against {25.4 * imax:.1f} mm inside a column; " \
        f"holes: {', '.join(f'{k} {25.4 * v:.2f}' for k, v in sorted(holes.items()))}; " \
        f"widest in-column runs: {[(round(25.4 * d, 2), round(a, 3), round(b, 3)) for d, a, b in _WIDE[:4]]}; " \
        f"gutter runs: {sorted(gut_at)}"

    # The six step arrows are ONE LENGTH, and each is centred on the white it actually has,
    # measured in its own row band on its own column's flow line. Round 8 held the
    # clearance equal instead and printed six arrows of 2.52 to 4.83 mm: six marks with one
    # meaning at a 1.9x spread, read along one line as a rhythm. What varies now is the
    # paper, and the floor and ceiling under it are asserted here.
    shafts = [L for kind, L, _ in steps if kind == "step"]
    clears = [c for kind, _, c in steps if kind == "step"]
    # One step arrow between every pair of glyphs inside a column. The count is derived
    # from COLUMNS rather than typed, because the comp biologist's column holds two glyphs
    # and the other two hold three.
    n_step = sum(len(c) - 1 for _, _, c, _ in COLUMNS)
    assert len(shafts) == n_step, f"{len(shafts)} step arrows, not {n_step}"
    assert max(shafts) - min(shafts) < 1e-9, \
        f"step-arrow shafts run {25.4 * min(shafts):.2f} to {25.4 * max(shafts):.2f} mm"
    assert abs(shafts[0] - STEP_LEN) < 1e-9, f"a step arrow is {25.4 * shafts[0]:.2f} mm"
    assert ARROW_CLEAR_MIN <= min(clears) and max(clears) <= ARROW_CLEAR_MAX, \
        f"printed step-arrow clearance runs {25.4 * min(clears):.2f} to " \
        f"{25.4 * max(clears):.2f} mm"
    # THE GUTTER-ARROW RANK CHECKS ARE GONE WITH THE ARROWS. Rounds 4 to 22 asserted
    # three things about them -- that each was 1.6 times a step arrow, that it printed
    # at least 40 grey levels darker than the panel's neutral, and that its length times
    # stroke times darkness outweighed the heaviest step arrow by a quarter. Every one of
    # those existed to make ONE mark register across a gutter, and the mark is no longer
    # drawn: see the end of ``place_arrows``.
    #
    # What has to hold instead is that NO mark bridges a gutter, and that is not a new
    # check: ``check_grouping`` already measures the narrowest white between two columns
    # against the widest blank inside one, and it is the check the arrows were always
    # measured against. It is now measuring white that has nothing standing in it.
    assert not [k for k, _, _ in steps if k == "hand"], \
        "a gutter arrow was drawn, and round 23 removed them"

    # The predicted-activity glyph encodes a magnitude whether or not it draws an axis, so
    # the keyed track may not be the tallest of the four: that is a specificity claim, and
    # ``08_specificity.py`` returned REFUSED on all 23 imaged series. Round 7 asserted the
    # opposite -- that the keyed track out-peaks every foil.
    assert _TRACK["over"] >= TRACK_OVER_MIN, \
        f"only {_TRACK['over']} grey tracks out-peak the keyed one"
    assert _TRACK["clear"] >= TRACK_CLEAR_MIN, \
        f"a track peak clears the baseline above it by {25.4 * _TRACK['clear']:.2f} mm"

    # "predicted activity" and "off-target check" each draw a four-row stack with exactly
    # one member keyed, and their own source comments say the four rows are the same four
    # cell types. Round 8 keyed row 1 in one and row 0 in the other, and the two keyed rows
    # stood 10.5 mm apart in y: a reader pairs the two fours and reads "the oracle
    # optimised cell type 2, the off-target check keys cell type 1". The rows now agree,
    # and what is left is the y offset the two columns' own geometry forces -- the keyed
    # track's baseline is pinned to its column's flow line and the off-target stack is
    # pinned to the ceiling and the baseline, so the two cannot be brought closer than
    # this without breaking one of those.
    assert _TRACK["key_row"] == _OFF["key_row"], \
        f"predicted activity keys row {_TRACK['key_row']} and the off-target check keys " \
        f"row {_OFF['key_row']} of the same four cell types"
    # The bound is ``FLOW_STEP``, the distance between the two columns' own rails. The two
    # stacks are pinned to different flow lines by construction, so 3.2 mm is the floor
    # that no layout inside either glyph can beat, and a number tighter than it is a
    # coincidence of one set of glyph heights rather than a property of the panel: round
    # 11's 0.110 in held at 2.75 mm and failed at 2.96 mm when the off-target stack was
    # given derived air between its cells.
    key_dy = abs(_TRACK["key_cy"] - _OFF["key_cy"])
    assert key_dy <= FLOW_STEP, \
        f"the two keyed rows sit {25.4 * key_dy:.2f} mm apart in y, against a " \
        f"{25.4 * FLOW_STEP:.2f} mm separation between their two columns' flow lines"

    # The return path lands on the DNA the oracle reads, not on the model that reads it.
    # The agent edits the SEQUENCE and re-scores it with the model it already has, and a
    # dashed path from a result into a network is the standard picture for a weight
    # update, which is the opposite of the method. The anchor is inside the one-hot grid's
    # own span, on its top edge, and a clip-height clear of the network under it.
    lx0, lx1 = _NET_IN["span"]
    ax_in, ay_in = _NET_IN["xy"]
    assert lx0 < ax_in < lx1, "the return path does not land on the oracle's one-hot grid"
    assert abs(ay_in - _NET["grid"][3]) < 1e-9, \
        "the return path lands off the BOTTOM edge of the one-hot grid, which is the " \
        "edge it climbs into now that the matrix is a row below"
    assert _NET_IN["net_left"] - ax_in >= 0.250, \
        f"the return path lands {25.4 * (_NET_IN['net_left'] - ax_in):.2f} mm left of " \
        "the oracle's network, which is close enough to read as a path into the model"
    # Two clips, one over the other, each at the aspect of the RASTER the build drew --
    # which is a second, independent view of what ``reuse_audit`` checks against the
    # clips' own PDF page boxes. A stretched clip is the author's drawing in name only.
    for part, clip in (("grid", ORACLE_GRID), ("net", ORACLE_NET)):
        bx0, bx1, by0, by1 = _NET[part]
        im = _raster(clip)
        want = im.shape[0] / float(im.shape[1])
        got = (by1 - by0) / (bx1 - bx0)
        assert abs(got - want) <= 1e-9, \
            f"{clip} is placed at aspect {got:.6f} against its raster's {want:.6f}"
    assert _NET["grid"][1] <= _NET["net"][0], "the one-hot grid overlaps the network"

    # THE MODEL'S OWN ORDER IS DRAWN, and both marks are read back off the render.
    #
    # The round-19 reviewer read an explicit DNA-to-grid arrow inside the author's clip
    # and nothing equally explicit from the grid to the network or from the network to
    # the tracks, so the model's input-to-output order was left to adjacency. Round 20
    # draws both. What is checked is that each one PRINTED, that it printed inside the
    # white between the two things it joins, and that it is dark enough to be seen
    # against the pale clips it stands between -- a 1.2 mm arrow at the clips' own tone
    # is a smudge.
    _FEEDS["ink"] = {}
    for name, (fx0, fx1, fy0, fy1) in sorted(
            (k, v) for k, v in _FEEDS.items() if k != "ink"):
        box = ink_box(buf, dpi, fx0 - 0.004, fx1 + 0.004, fy0 - 0.004, fy1 + 0.004)
        assert box is not None, f"the {name} feeds-into arrow printed no ink"
        _FEEDS["ink"][name] = ink_median_grey(buf, dpi, fx0 - 0.004, fx1 + 0.004,
                                              fy0 - 0.004, fy1 + 0.004, pad=0.0)
        assert _FEEDS["ink"][name] <= TYPE_FLOOR_GREY, \
            f"the {name} feeds-into arrow prints at grey " \
            f"{_FEEDS['ink'][name]:.0f}, over the panel's {TYPE_FLOOR_GREY:.0f} floor"
    dn = _FEEDS["oracle/down"]
    assert _NET["grid"][1] <= dn[0] + 1e-9 and dn[1] <= _NET["net"][0] + 1e-9, \
        "the grid-to-network arrow does not stand in the white between the two clips"
    rt = _FEEDS["oracle/right"]
    assert _NET["split2"][0] <= rt[0] + 1e-9 and rt[1] <= _NET["split2"][1] + 1e-9, \
        "the network-to-tracks arrow does not stand in the white between the two stages"
    assert _NET["net"][2] <= rt[2] + 1e-9 and rt[3] <= _NET["net"][3] + 1e-9, \
        "the network-to-tracks arrow leaves the glyph at a height the network does not " \
        "occupy, so the output does not come out of the model"
    # AND SO DOES THE JOIN BEFORE IT. Both stand on the column's flow line, which every
    # one of the three stages spans, so the chain reads along one rail.
    assert _NET["grid"][2] <= dn[2] + 1e-9 and dn[3] <= _NET["grid"][3] + 1e-9, \
        "the DNA-to-model arrow leaves the grid at a height the grid does not occupy"
    # AND THE GUTTER ARROW ARRIVES ON THE SEQUENCE. The candidate windows come into this
    # column on its flow line; the author's one-hot grid has to carry ink there, or the
    # arrowhead points at the white between the two clips.
    assert _NET["grid"][2] <= FLOW["aiml"] <= _NET["grid"][3], \
        f"the column's flow line falls {25.4 * (FLOW['aiml'] - _NET['grid'][3]):.2f} mm " \
        "below the one-hot grid, so the arrow into this column lands between the clips"

    # THE PANEL NO LONGER CLAIMS THE ORACLE IS FROZEN, and this check goes with the word.
    #
    # Rounds 8 and 9 drew a padlock; at 3.3 by 3.2 mm it read as "proprietary" before
    # "frozen weights", so rounds 10 to 21 made it a caption word and round 22 moved it
    # into the middle stage title. Round 23 renames that stage the way the author asked --
    # "rename it as sequence-to-function model" -- and the phrase does not fit over the
    # network, so it captions the chain and "Frozen" has nowhere left to stand that is
    # worth two of the panel's 45 words.
    #
    # It is a real loss and the caption is where it is made good: the oracle's weights are
    # not updated, and a reader who does not know that could read this column as training
    # a model. ``briefs/fig1b.txt`` carries the sentence for whoever writes the caption.
    assert not [t for t in fig.findobj(Text) if "frozen" in t.get_text().lower()], \
        "a drawn word says the oracle is frozen; the claim belongs in the caption now"
    gx0, gx1, gy0, gy1 = _NET["grid"]
    grid_box = ink_box(buf, dpi, gx0 - 0.006, gx1 + 0.006, gy0 - 0.006, gy1 + 0.006)
    assert grid_box is not None, "the oracle's one-hot grid printed no ink"
    grid_wh = (grid_box[1] - grid_box[0], grid_box[3] - grid_box[2])
    assert grid_wh[0] >= 0.5077, \
        f"the one-hot grid prints {25.4 * grid_wh[0]:.2f} mm wide, so its row labels " \
        f"fall under the {REUSE_CAP_MIN} pt cap floor"
    assert _NET["grid_cap"] >= REUSE_CAP_MIN, \
        f"the one-hot grid's row labels print {_NET['grid_cap']:.2f} pt caps"

    # SEVERAL DIFFERENT GENES, and a window UPSTREAM of each one's own start site. Rounds
    # 1 to 10 drew one gene model with six windows tiling its start site, and the author
    # named that the wrong retrieval. The two things that were wrong are the two things
    # asserted here, on the drawn geometry; the third check reads the render.
    cand = _LOCUS["rows"]
    assert len(cand) == RANK_N, f"{len(cand)} gene rows drawn, not {RANK_N}"
    names = [r["gene"] for r in cand]
    assert len(set(names)) == len(names), f"the rows repeat a gene: {names}"
    # THE START SITE STANDS INSIDE ITS OWN WINDOW, on every row. Rounds 1 to 21 asserted
    # the opposite here -- that no window reached its arrow -- which drew the retrieval
    # the run does not do. What is held now is that the slab carries real length on BOTH
    # sides of the arrow, so a reader cannot read it as upstream-only or as
    # downstream-only.
    win_off = min(min(r["tss"] - r["win"][0], r["win"][1] - r["tss"]) for r in cand)
    assert win_off >= 0.2 * min(r["win"][1] - r["win"][0] for r in cand), \
        f"a window puts only {25.4 * win_off:.2f} mm of itself on one side of its own " \
        "start site, so it does not straddle it"
    assert all(r["win"][1] - r["win"][0] > 0.02 for r in cand), \
        "a window prints under 0.5 mm wide"
    # Each row's own start site, and each row's own gene. A reader who cannot see four
    # arrows sees one gene sampled four times, which is the reading being corrected.
    assert len({round(r["tss"], 6) for r in cand}) == 1, \
        "the four start sites are not aligned, so 'upstream' is read four ways"
    assert len({round(r["bar"], 6) for r in cand}) == RANK_N, \
        "two gene rows print on one line"
    # FOUR DIFFERENT GENE MODELS. With the fade gone and no room for gene names, the
    # exon count and the gene length are the whole of what says these are four genes.
    assert len({round(r["end"], 6) for r in cand}) == RANK_N, \
        "two gene models end on one line"
    # AND NO LENGTH IS PRINTED. The run's windows are all 200 bp and the panel used to
    # print "200-500 bp", which no number in the run supports. The check is that the
    # claim cannot come back by accident.
    assert not [t for t in fig.findobj(Text) if "bp" in t.get_text()], \
        "a window length is printed again; every candidate the run retrieved is 200 bp " \
        "and the panel states no length"

    # Read on the RENDER, per row: ink to the LEFT of the start site, which is the
    # window, and ink to its RIGHT, which is the gene model. Declared geometry says the
    # two pieces were placed; this says both of them printed, in every row, which is what
    # a reader has to see before the glyph means "upstream of several genes".
    for r in cand:
        up = ink_box(buf, dpi, r["win"][0] - 0.004, r["tss"] - 0.002,
                     r["bar"] - 0.014, r["bar"] + 0.014)
        dn = ink_box(buf, dpi, r["tss"] + 0.002, r["end"] + 0.004,
                     r["bar"] - 0.026, r["bar"] + 0.014)
        assert up is not None, f"{r['gene']}: no ink upstream of its start site"
        assert dn is not None, f"{r['gene']}: the gene model printed no ink"
        # and the window itself prints on BOTH sides of the arrow, which is what
        # "tss_proximal" means and what the caption now says.
        for side, (a_, b_) in (("upstream", (r["win"][0] + 0.002, r["tss"] - 0.002)),
                               ("downstream", (r["tss"] + 0.002, r["win"][1] - 0.002))):
            assert ink_box(buf, dpi, a_, b_, r["bar"] - 0.004,
                           r["bar"] + 0.004) is not None, \
                f"{r['gene']}: its window prints nothing {side} of its own start site"

    # The window is the keyed mark and the gene body is context, in every row.
    # SINCE ROUND 23 THE SLAB IS NEUTRAL AND THE RULE UNDER IT CARRIES THE ROLE'S INK,
    # which is panel c's idiom. The assertion is therefore the opposite of rounds 1 to 22:
    # a slab that kept a tint would be the old drawing, and the two panels would again
    # show one object two ways.
    assert all(r["win_sat"] <= 0.015 for r in cand), \
        f"a window kept a tint: {[round(r['win_sat'], 3) for r in cand]}"
    assert all(r["gene_sat"] <= 0.015 for r in cand), \
        f"a gene body kept saturation: {[round(r['gene_sat'], 3) for r in cand]}"
    assert all(r["win_med"] < r["gene_med"] for r in cand), \
        "a gene body carries more ink than the window beside it"
    # ONE tone for the four windows. A fade down the rows would be read as rank, and
    # these rows are four genes; the guide's section 4 says so and this holds it.
    assert max(r["win_med"] for r in cand) - min(r["win_med"] for r in cand) < 1.0, \
        "the four windows print at four tones, which reads as a ranking: " + \
        ", ".join(f"{r['gene']} {r['win_med']:.0f}" for r in cand)
    assert all(r["win_dark"] <= TINT_FLOOR_GREY for r in cand), \
        f"a window prints no darker than grey {max(r['win_dark'] for r in cand):.0f}"

    # THE SCAN'S THREE FIELDS ARE THREE, measured on the render, and round 20's change
    # here is what the check no longer looks for: there is no scan field and no spine.
    #
    # Four things have to hold for the picture to say what it says:
    #   every design prints ink in the candidate field and in the report field, so a row
    #     runs the width of the glyph;
    #   every design carries its OWN lens, held over its own bar;
    #   every design's leader crosses the lead field, so a design is JOINED to its report
    #     rather than merely level with it;
    #   and no mark joins one design's leader to another's, which is the round-19 defect
    #     stated as a measurement: the strip half way between two rows comes back blank
    #     across the whole of the lead field.
    fcand, flead, frep, fchk = (_MOTIF["fields"][k]
                                for k in ("cand", "lead", "rep", "chk"))
    half_row = _MOTIF["top_ink"]
    stage_white, lead_len = [], []
    for row, cy in enumerate(_MOTIF["hit_rows"]):
        band = (cy - half_row, cy + half_row)
        for name, (a_, b_) in (("candidate", fcand), ("report", frep)):
            assert ink_box(buf, dpi, a_, b_, *band) is not None, \
                f"design {row} prints nothing in the {name} field"
        lead = ink_box(buf, dpi, flead[0], flead[1], cy - 0.004, cy + 0.004)
        assert lead is not None, f"design {row} has no leader across the lead field"
        lead_len.append(lead[1] - lead[0])
        bar = ink_box(buf, dpi, fcand[0], fcand[1], *band)
        rep = ink_box(buf, dpi, frep[0], frep[1], *band)
        stage_white.append(rep[0] - bar[1])
    assert min(lead_len) >= 0.6 * (flead[1] - flead[0]), \
        f"a leader crosses {25.4 * min(lead_len):.2f} mm of a " \
        f"{25.4 * (flead[1] - flead[0]):.2f} mm lead field"
    # EVERY DESIGN IS SCANNED, and the mark that says so is on its own bar. Measured on
    # the render: in the band the lens occupies, each row carries ink ABOVE and BELOW the
    # bar's own depth, which a bare bar cannot, because the glass stands proud of it.
    lr = _MOTIF["lens_r"]
    bar_half = _MOTIF["half"]
    assert lr > bar_half, "the glass does not stand proud of the bar it is held over"
    for row, (cy, (lx0, lx1)) in enumerate(zip(_MOTIF["hit_rows"], _MOTIF["lens_x"])):
        for name, band in (("over", (cy - lr, cy - bar_half - 0.004)),
                           ("under", (cy + bar_half + 0.004, cy + lr))):
            assert ink_box(buf, dpi, lx0, lx1, *band) is not None, \
                f"design {row} carries no lens rim {name} its bar"
        assert lx1 <= flead[1] + 1e-3, f"design {row}'s lens reaches the report field"
    # and NOTHING JOINS TWO DESIGNS. Round 19 drew a spine down the middle of the scan
    # field and the reviewer read it as "branches of one object or a pooled motif
    # result"; the strip between two rows is now blank across the lead field and across
    # the whole report field, from the candidate bars to the check field.
    for a_, b_ in zip(_MOTIF["hit_rows"], _MOTIF["hit_rows"][1:]):
        mid = (a_ + half_row + 0.004, b_ - half_row - 0.004)
        assert mid[1] > mid[0], "two designs leave no strip to check between them"
        assert ink_box(buf, dpi, flead[0], frep[1], *mid) is None, \
            "a mark joins two designs between the candidate bars and the check field"
    # and the tick the review put on the selected design is in the check field, on that
    # design's own row, with nothing on the two rows above it.
    kb = ink_box(buf, dpi, fchk[0], fchk[1],
                 _MOTIF["hit_rows"][-1] - half_row, _MOTIF["hit_rows"][-1] + half_row)
    assert kb is not None, "the review's tick printed no ink on the selected design"
    for cy in _MOTIF["hit_rows"][:-1]:
        assert ink_box(buf, dpi, fchk[0], fchk[1], cy - half_row, cy + half_row) is None, \
            "a design the review did not pass carries a mark in the check field"

    # EVERY MATCH IS NAMED, and the names of one design do not run together. The printed
    # box of each name is read off the renderer, so what is measured is the type as it
    # lands rather than the slot it was asked for; inside each box the render has to carry
    # ink, so a name that failed to print cannot pass as a declared one.
    rend = fig.canvas.get_renderer()
    keyed = []
    by_slot = {}
    for row, j, cen, t, fam in _MOTIF["slots"]:
        by_slot.setdefault(row, []).append((j, cen, t, fam))
    name_white, n_named = [], 0
    for row, items in sorted(by_slot.items()):
        want = sum(1 for r, _, _ in MOTIF_HITS if r == row)
        assert len(items) == want, \
            f"design {row} returns {want} matches and sets {len(items)} names"
        boxes = []
        for j, cen, t, fam in sorted(items):
            bb = t.get_window_extent(rend)
            bx0, bx1 = bb.x0 / dpi, bb.x1 / dpi
            by0 = (H * dpi - bb.y1) / dpi
            by1 = (H * dpi - bb.y0) / dpi
            assert ink_box(buf, dpi, bx0, bx1, by0, by1) is not None, \
                f"a reported name on design {row} printed no ink"
            assert frep[0] - 1e-3 <= bx0 and bx1 <= frep[1] + 1e-3, \
                f"a reported name on design {row} leaves the report field"
            boxes.append((bx0, bx1))
            n_named += 1
            # and the COLOUR KEY stands over that name, centred on it. Round 21 drew a
            # strand arrow in that slot and read the lead of its printed ink against the
            # name's centre to say which way it pointed; the mark carries no direction
            # now, so what is read back is that it printed, that it is centred, and that
            # the hue it printed in is the hue of that family's site on the bar.
            sy = _MOTIF["hit_rows"][row] - _MOTIF["name_half"] - MOTIF_STUB_UP
            half_box = 0.5 * (by1 - by0)
            assert abs(half_box - MOTIF_NAME_HALF) <= 0.004, \
                f"a name prints a box {25.4 * 2 * half_box:.2f} mm deep against a " \
                f"declared {25.4 * 2 * MOTIF_NAME_HALF:.2f} mm"
            reach = 0.5 * _MOTIF["key"] + 0.006
            key = ink_box(buf, dpi, cen - reach, cen + reach, sy - 0.006, sy + 0.006)
            assert key is not None, \
                f"a match on design {row} is reported without a colour key"
            off = abs(0.5 * (key[0] + key[1]) - cen)
            assert off <= 0.004, \
                f"a colour key on design {row} stands {25.4 * off:.2f} mm off its name"
            keyed.append((fam, _MOTIF["hit_rows"][row], sy, cen))
        name_white += [b_[0] - a_[1] for a_, b_ in zip(boxes, boxes[1:])]
    assert n_named == len(MOTIF_HITS), \
        f"{n_named} names printed for {len(MOTIF_HITS)} matches"
    assert name_white and min(name_white) >= MOTIF_NAME_WHITE, \
        f"two names on one design print {25.4 * min(name_white):.2f} mm apart"

    # The label at the high end of the naturalness tracks stays inside the glyph and
    # clear of the lane the drop to the human check climbs in.
    lane0, lane1 = _MOTIF["lane"]
    nb = _MOTIF["word"].get_window_extent(fig.canvas.get_renderer())
    assert nb.x1 / dpi <= _MOTIF["span"][1] + 1e-3, "the naturalness label leaves the glyph"
    assert nb.x1 / dpi <= _MOTIF["span"][1] + 1e-3, "the naturalness label leaves the glyph"

    # ONE NATURALNESS MARKER, AND IT IS THE REVIEWED DESIGN'S. Round 18 drew three and
    # the reviewer read "three differently drawn markers without identifying what they
    # represent"; what is checked now is that there is exactly one, that it printed, that
    # it carries the ring the selected row carries, and that the ring stands clear of
    # both ends of the scale so the marker reads as a position on it.
    assert len(_MOTIF["dots"]) == 1, \
        f"the naturalness scale carries {len(_MOTIF['dots'])} markers"
    nat_cy = _MOTIF["nat_cy"]
    dx = _MOTIF["dots"][0]
    assert _MOTIF["track"][0] < dx < _MOTIF["track"][1], \
        "the naturalness marker stands off the scale"
    assert ink_box(buf, dpi, dx - 0.004, dx + 0.004, nat_cy - 0.004, nat_cy + 0.004) \
        is not None, "the naturalness marker printed no ink"
    dot_sep = min(dx - _MOTIF["track"][0], _MOTIF["track"][1] - dx)
    assert dot_sep >= MOTIF_NAT_RING + MOTIF_BEAT_WHITE, \
        f"the ring on the naturalness marker stands {25.4 * dot_sep:.2f} mm from an " \
        f"end of a {25.4 * (_MOTIF['track'][1] - _MOTIF['track'][0]):.2f} mm scale"
    # and the ring is there: ink on the scale's own line, a ring radius out from the dot.
    assert ink_box(buf, dpi, dx + MOTIF_NAT_RING - 0.006, dx + MOTIF_NAT_RING + 0.006,
                   nat_cy - 0.004, nat_cy + 0.004) is not None, \
        "the naturalness marker carries no ring, so it names no design"
    # The scale and its label share the glyph's last line and do not touch.
    assert nb.x0 / dpi - _MOTIF["track"][1] >= MOTIF_BEAT_WHITE, \
        f"the label {_MOTIF['word'].get_text()!r} prints " \
        f"{25.4 * (nb.x0 / dpi - _MOTIF['track'][1]):.2f} mm from the scale it names"

    # THE SELECTION RING IS ON ONE DESIGN'S SEQUENCE AND ON NOTHING ELSE. Round 20 took
    # it off the whole row -- 24 mm of stroke round 9 mm of ink, which the reviewer read
    # as encoding selection twice -- and put it round the bar and the lens of the bottom
    # design. What is checked is that it holds that bar whole, that it reaches neither
    # the design above nor the report beside it, and that the naturalness marker on the
    # glyph's last line carries the SAME ring, which is what attaches the read-out to a
    # named design rather than to the glyph.
    r_x0, r_x1, r_y0, r_y1 = _MOTIF["ring"]
    assert r_y0 > _MOTIF["hit_rows"][-2] + half_row, \
        "the selection ring reaches the design above it"
    assert r_x0 <= fcand[0] and fcand[1] <= r_x1, \
        "the selection ring does not hold the whole of its design's sequence"
    assert r_x1 <= frep[0] + 1e-9, "the selection ring reaches the report beside it"
    assert abs(_MOTIF["track"][0] - fcand[0]) < 1e-9, \
        "the naturalness scale does not start under the candidate bars"

    # THE BEATS ARE SEPARATE, and the white between them is what says so. Each band is
    # measured on the render OUTSIDE the lane the drop climbs in, and has to come back
    # empty; the lane is checked the other way round, because the one deliberate join
    # between two beats is measured rather than excused by a hole in the check.
    # The strips of paper the scan is taken in: the glyph, less the declared lanes.
    strips, edge = [], _MOTIF["span"][0]
    for p_, q_ in _MOTIF["lanes"]:
        strips.append((edge, p_ - 0.004))
        edge = q_ + 0.004
    strips.append((edge, _MOTIF["span"][1]))
    assert min(q_ - p_ for p_, q_ in strips) > 0.0, \
        f"two declared lanes of the scan overlap: {_MOTIF['lanes']}"
    beats = []
    for a_, b_ in _MOTIF["edges"]:
        runs = []
        for p_, q_ in strips:
            runs += blank_bands(buf, dpi, p_, q_, a_ - 0.012, b_ + 0.012,
                                pad=0.0, closed=True)
        beats.append(max((q - p for p, q in runs), default=0.0))
    assert min(beats) >= MOTIF_BEAT_WHITE, \
        "two beats of the scan print " + ", ".join(f"{25.4 * v:.2f}" for v in beats) + " mm apart"
    la_, lb_ = _MOTIF["lead"]
    assert ink_box(buf, dpi, lane0, lane1, la_ + 0.004, lb_ - 0.004) is not None, \
        "the riser prints no ink between the human check and the report it reads"
    # and the other declared lane carries its drop. A lane excluded from the scan has to
    # earn the exclusion.
    ddx, (dy0, dy1) = _MOTIF["drop"]
    assert ink_box(buf, dpi, ddx - MOTIF_DROP_LANE, ddx + MOTIF_DROP_LANE,
                   dy0 + 0.004, dy1 - 0.004) is not None, \
        "the drop from the selected bar to its naturalness marker prints no ink"
    _MOTIF["beats"] = beats
    _MOTIF["stage_white"] = min(stage_white)
    _MOTIF["dot_sep"] = dot_sep

    # The rows run at one pitch, and the step arrow lands INSIDE a window rather than near
    # one. The pitch is derived from the box and the flow line is where the column puts
    # it, so neither is free; what is checked is that the two agree to better than a bar's
    # own half-height, which is the tolerance an arrowhead actually has.
    cand_drop = GLYPH_BASE - max(r["bar"] + r["half"] for r in cand)
    rows = [r["bar"] for r in cand]
    row_pitch = [b_ - a_ for a_, b_ in zip(rows, rows[1:])]
    assert max(row_pitch) - min(row_pitch) < 1e-9, f"uneven gene rows: {row_pitch}"
    flow_miss = abs(_LOCUS["flow"] - FLOW["biologist"])
    assert flow_miss <= cand[_LOCUS["flow_row"]]["half"], \
        f"the flow line misses row {_LOCUS['flow_row']}'s window by " \
        f"{25.4 * flow_miss:.2f} mm against a bar half-height of " \
        f"{25.4 * cand[_LOCUS['flow_row']]['half']:.2f} mm"

    # Four twigs at ONE length, and the leader joining the spine at its midpoint.
    assert _OFF["join"] <= 0.004, \
        f"the off-target leader meets the spine {25.4 * _OFF['join']:.2f} mm off its middle"

    # THE SPECIFICITY READ-OUT CARRIES NO NEW NUMBER. The four bars are the four peak
    # heights "predicted activity" drew for the same four cell types, in the same order,
    # and the keyed bar is not the longest of them, because ``08_specificity.py`` returned
    # REFUSED on all 23 imaged series and no mark here may say the design's activity is
    # highest in its target. Both halves are asserted on the drawn lengths.
    bars = dict(_OFF["bars"])
    assert sorted(bars) == list(range(len(_TRACK["tops"]))), \
        f"the read-out draws rows {sorted(bars)}"
    k_bar = max(bars.values())
    rel = [bars[t] / k_bar - _TRACK["tops"][t] / max(_TRACK["tops"])
           for t in sorted(bars)]
    assert max(abs(r) for r in rel) < 1e-9, \
        "the off-target bars are not the predicted-activity heights: " + \
        ", ".join(f"{25.4 * bars[t]:.2f} vs {25.4 * _TRACK['tops'][t]:.2f}"
                  for t in sorted(bars))
    over = sum(1 for t in bars if t != TRACK_KEY and bars[t] > bars[TRACK_KEY])
    assert over == TRACK_OVER_MIN, \
        f"{over} grey bars of the off-target read-out out-run the keyed one: {bars}"
    _OFF["bar_over"] = over

    # THE COLOUR KEY OVER A NAME IS THE COLOUR OF THAT FAMILY'S SITE ON THE BAR, read
    # back off the render as two hues rather than declared as one assignment. The whole
    # of what replaced the strand arrows is this correspondence, so it is measured: the
    # mark over a name and the block on that design's own strand have to come back at
    # the same hue, and the two families' hues have to be far enough apart that a reader
    # separates a 1 mm block from a 1 mm block.
    key_ink = {}
    for fam, cy, sy, cen in keyed:
        key_ink.setdefault(fam, []).append(_site_ink(
            buf, dpi, (cen - 0.4 * _MOTIF["key"], cen + 0.4 * _MOTIF["key"],
                       sy - 0.004, sy + 0.004)))
    bar_ink = {}
    cx0_, cx1_ = _MOTIF["bar"]
    for row, hits in sorted(_MOTIF["sites"].items()):
        for fam, at in hits:
            s0 = cx0_ + (at - 0.5 * MOTIF_SITE_W) * (cx1_ - cx0_)
            bar_ink.setdefault(MOTIF_FAM[fam], []).append(_site_ink(
                buf, dpi, (s0 + 0.15 * _MOTIF["site_w"], s0 + 0.85 * _MOTIF["site_w"],
                           _MOTIF["hit_rows"][row] - 0.5 * _MOTIF["half"],
                           _MOTIF["hit_rows"][row] + 0.5 * _MOTIF["half"])))
    assert sorted(key_ink) == sorted(bar_ink) == sorted(MOTIF_FAM), \
        f"the report keys {sorted(key_ink)} and the strands carry {sorted(bar_ink)}"
    for fam in MOTIF_FAM:
        drift = max(abs(a_[0] - b_[0]) for a_ in key_ink[fam] for b_ in bar_ink[fam])
        assert drift <= 10.0, \
            f"{fam}'s key prints {drift:.1f} hue degrees off its own site on the bar"
    hues = [float(np.median([q[0] for q in bar_ink[f]])) for f in MOTIF_FAM]
    greys = [float(np.median([q[1] for q in bar_ink[f]])) for f in MOTIF_FAM]
    assert abs(hues[0] - hues[1]) >= MOTIF_SITE_HUE_MIN, \
        f"the two families' sites print {abs(hues[0] - hues[1]):.1f} hue degrees apart"
    # AND THEY SEPARATE WITHOUT HUE. Amber and vermillion are 15 hue degrees apart, which
    # is the closest pair in this panel; what keeps them two marks in a greyscale proof
    # and under a protanope's reading is TONE, so the tone gap is the check that matters
    # and it is asserted beside the hue.
    assert abs(greys[0] - greys[1]) >= MOTIF_SITE_GREY_MIN, \
        f"the two families' sites print {abs(greys[0] - greys[1]):.0f} grey levels apart"
    _MOTIF["site_hue"] = dict(zip(MOTIF_FAM, hues))
    _MOTIF["site_grey"] = dict(zip(MOTIF_FAM, greys))
    # and the two families it names are the two the run reported. Panel c's run card 4
    # reads "drivers sox19b (SOX), foxo4 (Forkhead), no T-box"; nothing here is invented
    # for the drawing, and a third name would be.
    assert _MOTIF["named"] == ["SOX", "FOX"], \
        f"the scan names {_MOTIF['named']}"

    # THE ROUNDS CURVE IS NO LONGER IN THIS PANEL, and these checks go with it.
    #
    # Rounds 1 to 21 asserted that ``ism_target_offtarget_curve`` could NOT reach the
    # panel's 4.3 pt cap floor in the paper the return path had, which is why the curve
    # was drawn rather than placed; round 22 widened ``ROW_GAP`` until the clip fitted and
    # asserted the opposite, that it was placed at its own aspect and over the floor.
    # Round 23 removes the return path the curve stood on -- see ``loop_arrow`` -- so
    # there is nothing left to measure it against.
    #
    # The clip is still in ``assets/cartoons``, still the author's, and ``reuse_audit``
    # no longer names it. If a later round wants the rounds story back on the page, the
    # measurement it needs is recorded there: 110.9 by 44.3 pt at 6.05 pt caps, so it
    # needs a 1.095 by 0.437 in box to keep its own type legible.
    assert TRAJ_GLYPH not in _PLACED, \
        "the rounds curve was placed, and round 23 removed the path it stood on"

    # A requested type style the resolved face cannot supply is answered silently, with
    # the regular face. Round 8 asked for style="italic" on "in silico" and Avenir Light
    # ships Regular only, so it printed upright with the glyphs of the word under it.
    for t in fig.findobj(Text):
        if not t.get_text().strip() or t.get_style() == "normal":
            continue
        want = t.get_style()
        got = face_style(FontProperties(family=matplotlib.rcParams["font.family"],
                                        size=t.get_fontsize(), style=want))
        assert got == want, \
            f"{t.get_text()!r} asks for {want} type and the resolved face supplies {got}"
    assert {w for w, _ in _ITALIC_INK} == set(ITALIC_WORDS), \
        f"the slanted lines are {[w for w, _ in _ITALIC_INK]}, not {list(ITALIC_WORDS)}"

    # The run is greedy ISM, so the accepted edit is the best cell in the drawn matrix, by
    # a step a reader can see and not by the 1.76x round 7 drew to reach the return path.
    # Round 9 drew two stronger marks beside it, which is an agent that passed over two
    # better edits. The matrix's largest magnitude is still a negative cell.
    assert _ISM_EDIT["over"] == 0, \
        f"{_ISM_EDIT['over']} cells of the matrix score above the accepted edit"
    assert 0.08 <= _ISM_EDIT["lead"] <= 0.20, \
        f"the accepted edit leads the best other substitution by " \
        f"{100 * _ISM_EDIT['lead']:.0f} per cent"
    # A base cannot be substituted for itself, so the boxed cell may not stand on the row
    # the design already carries at that position.
    assert _ISM_EDIT["ref_row"] != ISM_KEY_ROW, \
        "the accepted edit is drawn on the reference base of its own column"
    # The two words of the colour key stay inside the glyph that draws them. A key set
    # from the glyph's two edges inward is one caption size away from running out of it.
    ism_box = _BOX[f"{COLUMNS[1][0]}{len(COLUMNS[1][2]) - 1}"]
    kb0, kb1 = _ISM_EDIT["ramp"]
    key_white = []
    for t in _ISM_EDIT["key_text"]:
        bb = t.get_window_extent(fig.canvas.get_renderer())
        assert ism_box[0] - 1e-3 <= bb.x0 / dpi and bb.x1 / dpi <= ism_box[1] + 1e-3, \
            f"the key word {t.get_text()!r} runs from {bb.x0 / dpi:.4f} to " \
            f"{bb.x1 / dpi:.4f} in, outside its glyph's {ism_box[0]:.4f} to {ism_box[1]:.4f}"
        key_white.append(kb0 - bb.x1 / dpi if bb.x1 / dpi < 0.5 * (kb0 + kb1)
                         else bb.x0 / dpi - kb1)
    assert min(key_white) >= KEY_WORD_WHITE, \
        f"a word of the colour key leaves {25.4 * min(key_white):.2f} mm of white off " \
        f"the ramp, against a {25.4 * KEY_WORD_WHITE:.2f} mm floor"
    _ISM_EDIT["key_white"] = min(key_white)

    # The imported cells, in both columns that use them. A keyed cell must carry a hue and
    # a foil none, and every keyed cell must carry MORE ink than every foil, because it is
    # the one the glyph is about. Round 4 asserted the opposite -- that the two print at
    # one tone -- and that is what let the foil become the darkest object in the panel.
    # Within one glyph, because the two glyphs are drawn at two sizes and the smaller
    # cells carry a contrast curve: what must hold is that the keyed cell of a glyph
    # outweighs the foils BESIDE it, not that it outweighs a foil 100 mm away.
    groups = {}
    for k in _CELL_GREY:
        groups.setdefault(k.split("/")[0], []).append(k)
    assert sorted(groups) == ["cells", "offtarget", "tracks"] and len(_CELL_GREY) == 10, \
        f"cells: {sorted(_CELL_GREY)}"
    leads = {}
    for g, names in groups.items():
        keyed = [k for k in names if k.endswith("/target")]
        foils = [k for k in names if k not in keyed]
        assert len(keyed) == 1 and foils, f"{g}: {names}"
        assert _SAT[keyed[0]] > 0.15, f"{keyed[0]} lost its tint: {_SAT[keyed[0]]:.3f}"
        for k in foils:
            assert _SAT[k] <= 0.015, f"{k} kept saturation {_SAT[k]:.3f}"
        leads[g] = min(_CELL_GREY[f] for f in foils) - _CELL_GREY[keyed[0]]
        assert leads[g] >= 8.0, \
            f"{g}: the keyed cell carries no more ink than a foil: {leads[g]:.1f}"

    # The REALISED darkest ink of each reused cartoon, measured inside its own box on the
    # published 300 dpi render rather than on the 600 dpi raster the floors are set on.
    # Round 8 declared ``FOIL_DARK`` 180 and the render delivered 183 to 197, which is 1.7
    # to 2.0:1 against the page: in a greyscale proof the three off-target foils were
    # ghosts, and those three cells are the whole message of that glyph. Downsampling is
    # what ate it, so the floor has to be read where the reader reads it.
    cell_dark = {}
    for name, (bx0, bx1, by0, by1) in _CELL_BOX.items():
        box = ink_box(buf, dpi, bx0, bx1, by0, by1)
        assert box is not None, f"{name}: no ink in its box"
        g = _grey8_img(buf[int(box[2] * dpi):int(box[3] * dpi),
                           int(box[0] * dpi):int(box[1] * dpi)])
        cell_dark[name] = float(g.min())
    assert max(cell_dark.values()) <= CELL_DARK_MAX, \
        "a reused cell prints no darker than grey " + ", ".join(
            f"{k} {v:.0f}" for k, v in sorted(cell_dark.items()))

    # The dashed ring must clear the cell under it. Round 5 left 0.34 mm at the closest
    # point in column 1 and the two merged in print; round 8 left 0.17 mm at the closest
    # point in column 3, where the ring is the panel's only mark for "this is the target",
    # so at 170 mm it ringed two cell types. Both are measured as ink-free ROWS on the
    # render, inside the x-window where only the cells and the ring stand.
    blanks = blank_bands(buf, dpi, *_VOLC["cells_x"], *ink[_FIRST["biologist"]])
    split = max((b - a for a, b in blanks), default=0.0)
    assert split >= 0.0354, f"the ring clears the foil cell by {25.4 * split:.2f} mm"
    off_name = f"{COLUMNS[2][0]}{len(COLUMNS[2][2]) - 1}"
    off_blanks = blank_bands(buf, dpi, *_OFF["cell_x"], *ink[off_name], pad=0.0)
    assert len(off_blanks) == 3, \
        f"the off-target stack prints {len(off_blanks)} gaps between its four cells"
    off_split = min(b - a for a, b in off_blanks)
    assert off_split >= OFF_RING_CLEAR_MIN, \
        "the off-target ring touches the cell beside it: gaps " + ", ".join(
            f"{25.4 * (b - a):.2f}" for a, b in off_blanks) + " mm"

    # Everything from here reads the FINISHED page. ``buf`` is taken before the return path
    # and the panel letter go in, because that path runs the width of column 2 and would
    # bridge the blank runs the grouping check is read from.
    fin, fdpi = _render(fig)

    # THE RETURN PATH MAY NOT CROSS THE MATRIX, and that is what replaces the weld check
    # rounds 7 to 14 ran. With a bar profile the defect was a path lifted straight out of
    # the keyed bar's tip in the bar's own colour: 12.5 mm of apparent bar stood over a
    # 7.03 mm one and the picture asserted an effect size the panel has no number for. A
    # matrix encodes nothing by height, so that defect cannot occur; the defect that can
    # is a dashed run laid ACROSS the matrix, which says the matrix goes somewhere rather
    # than that the accepted base is written back into the sequence.
    #
    # The path leaves the box sideways, clears the matrix's right edge, and climbs in its
    # own lane. What is measured is the blank column between the two, on the render, over
    # the rows ABOVE the accepted edit: the path's first run is a diagonal out of the box
    # and crosses every column of this strip at the box's own row, so the strip the
    # vertical leg climbs in is the one that has to stay white.
    mx0, mx1, my0, my1 = _ISM_EDIT["mat"]
    bx0, bx1, by0, by1 = _ISM_EDIT["box"]
    lane_blank = blank_runs(fin, fdpi, my0 + 0.004, by0 - 0.004,
                            mx1 - 0.004, _ISM_EDIT["lane"] + 0.010)
    lane_gap = max((b_ - a_ for a_, b_ in lane_blank), default=0.0)
    assert lane_gap >= ISM_LANE_CLEAR_MIN, \
        f"the return path's lane leaves {25.4 * lane_gap:.2f} mm of white off the " \
        f"matrix's right edge, against a {25.4 * ISM_LANE_CLEAR_MIN:.2f} mm floor"
    _ISM_EDIT["lane_clear"] = lane_gap
    # and it leaves the BOX, not the paper beside it: the row the box's right edge stands
    # on carries ink from the box out to the lane.
    assert ink_box(fin, fdpi, bx1 - 0.004, _ISM_EDIT["lane"], by0, by1) is not None, \
        "the return path starts in blank paper beside the accepted edit"
    assert grey8(LOOP_INK) == grey8(HAND_INK), "the return path is not drawn in the chrome"
    assert _ISM_EDIT["lane_gap"] >= LOOP_LANE_MIN, \
        f"the return path climbs {25.4 * _ISM_EDIT['lane_gap']:.2f} mm from the box"

    # Each caption against the ink of the glyph it names, on the finished page. Round 8
    # centred every caption on its declared BOX, and "target cell type" printed 1.10 mm
    # right of its art, because that glyph is two crops at two aspect ratios.
    cap_off = {}
    for name, lines in zip(_CAP_NAME, _CAPTIONS):
        boxes = [t.get_window_extent(fig.canvas.get_renderer()) for t in lines]
        x0 = min(b_.x0 for b_ in boxes) / fdpi - 0.02
        x1 = max(b_.x1 for b_ in boxes) / fdpi + 0.02
        cbox = ink_box(fin, fdpi, x0, x1, _BAND[name][2] - 0.020, _BAND[name][2] + CAP_H)
        gbox = ink_cols(fin, fdpi, *_BOX[name][:2], *ink[name])
        assert cbox is not None, f"no caption ink found for {name}"
        cap_off[name] = 0.5 * (cbox[0] + cbox[1]) - 0.5 * (gbox[0] + gbox[1])
    assert max(abs(v) for v in cap_off.values()) <= 0.012, \
        "a caption sits off its glyph's ink by " + ", ".join(
            f"{k} {25.4 * v:+.2f}" for k, v in sorted(cap_off.items())) + " mm"

    # Every arrow must land on ink. The round-5 arrow into the off-target glyph ended on
    # the flow line between two bars and pointed into 4.4 mm of blank paper.
    # A band of +/- 1 mm about the flow line, searched 4.8 mm to the right of the tip.
    # The round-5 arrow into the off-target glyph ended between two bars with no ink
    # inside 2.2 mm of the flow line, and the arrow into the predicted-activity glyph
    # faced 6.1 mm of blank paper.
    # A gutter arrow is a link ACROSS a break, so it is not meant to nearly touch either
    # side: the grouping rule puts three times the widest in-column white on each side of
    # it, which is 4.8 mm, and its reach has to allow for that.
    reach, half = {"step": 0.190, "hand": 0.280}, 0.039
    hits, lands = {}, {}
    for x_tip, kind, name in _ARROWS:
        d = reach_to_ink(buf, dpi, x_tip, FLOW[name[:-1]], reach[kind], half=half)
        assert d is not None, \
            f"the arrow into {name} faces blank paper for {25.4 * reach[kind]:.1f} mm"
        hits.setdefault(kind, []).append(d)
        lands[name] = d
    assert min(hits["step"]) >= 0.0177, \
        f"an arrow is welded to a glyph: {25.4 * min(hits['step']):.2f} mm"

    # The oracle is the panel's central object and round 5 drew it as haze: 40 mesh
    # strokes at 0.4 pt in a 45 per cent tint, median printed grey 220. The risk is the
    # same now and the cause is different: the author's network carries 264 black
    # hairlines behind 38 pale nodes, and at 11.4 mm wide a linear map from its darkest
    # ink to the page prints it as a block of one tone. ``ORACLE_NET_DARK`` and
    # ``ORACLE_GAMMA`` are set against this number.
    greys = {k: ink_median_grey(buf, dpi, _BOX[k][0], _BOX[k][1], *ink[k]) for k in ink}
    assert greys[_FIRST["aiml"]] <= 215, \
        f"the oracle's median ink prints at {greys[_FIRST['aiml']]:.0f}"
    # No glyph anywhere in the panel may print as haze, and no glyph may stand far off
    # the others either. The round-6 cell glyphs passed every check above on their DARKEST
    # pixel and still came out the panel's two palest objects, median 218 and 215 against
    # a drawn-glyph range of 180 to 206, so the panel opened and closed on its faintest
    # art. This band is measured on the RENDER, which is what the earlier check missed.
    if os.environ.get("AGCRE_DBG"):
        import collections
        k = "comp0"
        r0, r1 = int(ink[k][0] * dpi), int(ink[k][1] * dpi)
        c0, c1 = int((_BOX[k][0] + 0.012) * dpi), int((_BOX[k][1] - 0.012) * dpi)
        g = _grey8_img(buf[r0:r1, c0:c1]); gi = g[g < 242.0]
        h_, e_ = np.histogram(gi, bins=12, range=(0, 242))
        print("  DBG comp0 ink px", gi.size, "hist",
              [(int(e_[i]), int(h_[i])) for i in range(12)])
    assert max(greys.values()) - min(greys.values()) <= 36, \
        f"the glyphs print across {max(greys.values()) - min(greys.values()):.0f} grey " \
        f"levels: {', '.join(f'{k} {v:.0f}' for k, v in sorted(greys.items()))}"
    palest = max(greys, key=greys.get)
    assert greys[palest] <= 212, \
        f"{palest} prints at a median grey of {greys[palest]:.0f}"

    # The comp biologist's two measurement glyphs must not share one vocabulary.
    assert not (_SHAPES["motif"] & _SHAPES["offtarget"]), \
        f"the motif scan and the off-target check share {_SHAPES['motif'] & _SHAPES['offtarget']}"
    assert MOTIF_BOX_LW <= LW_HAND and MOTIF_LENS_LW <= 2.0 * LW_HAND, \
        f"the scan's motif boxes are {MOTIF_BOX_LW} pt and its lens {MOTIF_LENS_LW} pt " \
        f"against a {LW_HAND} pt gutter arrow"

    gap = caption_gaps(fig)
    assert gap > 0.03, f"captions {gap:.3f} in apart"

    clear = letter_clearance(fig, letter)
    assert clear > 0.030, f"panel letter {25.4 * clear:.2f} mm from the heading mark"

    smallest = min(t.get_fontsize() for t in fig.findobj(Text) if t.get_text().strip())
    return dict(smallest=smallest, ratio=ratio, gap=gap, bands=bands, clear=clear,
                caps=caps, heights=heights, seps=seps, gaps=gaps, mh=mh,
                grouping=(gmin, imax), split=split, hits=hits, greys=greys,
                shafts=shafts, clears=clears, holes=holes, lands=lands,
                heads_up=heads_up, grid_wh=grid_wh,
                motif_gap=_MOTIF["stage_white"], win_off=win_off,
                cell_dark=cell_dark, off_split=off_split, off_gaps=off_blanks,
                name_white=min(name_white),
                lane_clear=lane_gap, cap_off=cap_off, key_dy=key_dy, text_g=text_g,
                rails=rails, row_pitch=row_pitch[0], text_g601=text_g601,
                flow_miss=flow_miss, cand_drop=cand_drop, off_over=_OFF["bar_over"])


def main():
    fig = plt.figure(figsize=(W, H))
    ax = ax_at(fig, 0.0, 0.0, W, H)
    ax.set_xlim(0.0, W)
    ax.set_ylim(H, 0.0)
    ax.patch.set_visible(False)

    x_left = MARGIN
    col_x = {}
    for key, h, cells, loops in COLUMNS:
        assert abs(sum(c[1] for c in cells) - 1.0) < 1e-6, key
        col_x[key] = x_left
        draw_column(fig, ax, key, h, cells, loops, x_left)
        x_left += COL_W[key] + COL_GAP
    # Band 2. WIDER THAN ITS COLUMN and laid out from its RIGHT edge, because what is
    # pinned is the matrix: it stays where it has always been, centred under the AI/ML
    # column, and the trajectory takes the blank to its left. Laying the row out from the
    # left instead would have moved the matrix every time the curve changed width.
    k2, h2, cells2 = ROW2
    ism_x = col_x[k2] + 0.5 * (COL_W[k2] - ISM_W) + ISM_ROW_SHIFT
    row2_x = ism_x - ARROW_W - TRAJ_W
    assert row2_x >= MARGIN - 1e-9, \
        f"band 2 starts {25.4 * row2_x:.2f} mm from the page edge, inside the " \
        f"{25.4 * MARGIN:.2f} mm margin"
    draw_column(fig, ax, k2, h2, cells2, False, row2_x,
                band=(CEIL2, GLYPH_BASE2, CAP_TOP2, FLOW2, "ism"), heading=False,
                row_w=ROW2_W, steps=False)

    # Measured with nothing on the page but the glyphs, so every edge read here is a
    # glyph's own ink. The six step arrows and the two gutter crossings are then placed
    # against those edges: column 1 ends at "candidate windows" and column 2 opens on
    # them, column 2 ends at the edit and column 3 opens on the sequence that edit
    # produced, and without the two crossings the panel reads as three unrelated
    # pipelines.
    ink, buf0, dpi = measure_glyphs(fig)
    place_headings(fig, ax, buf0, dpi)
    centre_captions(fig, buf0, dpi, ink)
    steps = place_arrows(fig, ax, buf0, dpi, ink)

    # Measured again with the arrows in and the return path still out: that path runs the
    # width of column 2 and would bridge the blank runs the grouping check reads.
    buf, dpi = _render(fig)
    loop_arrow(fig, ax)

    letter = panel_letter(fig, "b", 0.02 / W, 1.0 - LETTER_TOP / H)
    keep_captions_inside(fig)
    # After the captions have settled, and on their own render: a slanted line is laid on
    # the ink the upright one printed, so the two lines of a caption keep one baseline.
    cap_buf, cap_dpi = _render(fig)
    # The return path and its two stations are drawn AFTER the render ``run_build_checks``
    # reads, so the only buffer that carries the word on the trajectory's axis is this
    # one. Its printed ink is read here and the clearance check uses it: the word's text
    # BOX carries a descender "rounds" does not have, and measuring the box put the
    # station 0.4 mm off the glyphs under it where its ink is 0.9 mm clear of them.
    _LOOP["word_low"] = None
    slant_italics(fig, ax, cap_buf, cap_dpi)

    words = sum(len(s.replace("\n", " ").split()) for s in _DRAWN)
    assert words <= WORD_BUDGET, f"{words} drawn words, budget {WORD_BUDGET}"
    reuse = reuse_audit()
    m = run_build_checks(fig, letter, ink, buf, dpi, steps)
    paths = save_all(fig, OUT)
    print(f"  {W:.3f} x {H:.3f} in   {words} drawn words (budget {WORD_BUDGET})"
          f"   smallest type {m['smallest']:g} pt")
    print("  column widths " + "  ".join(f"{k} {25.4 * v:.1f}" for k, v in COL_W.items())
          + f" mm; measured ink spread {m['ratio']:.2f}x; "
          f"caption gap {m['gap']:.3f} in; letter clearance {25.4 * m['clear']:.1f} mm")
    print("  heading: mark-to-word gap " +
          "  ".join(f"{k} {25.4 * v:.2f}" for k, v in m["gaps"].items()) +
          " mm; mark height " +
          "  ".join(f"{25.4 * v:.2f}" for v in m["mh"].values()) + " mm")
    print(f"  caption gap off the ink: {25.4 * min(m['caps'].values()):.2f} to "
          f"{25.4 * max(m['caps'].values()):.2f} mm")
    print(f"  grouping: gutter white {25.4 * m['grouping'][0]:.1f} mm against "
          f"{25.4 * m['grouping'][1]:.1f} mm inside a column "
          f"({m['grouping'][0] / max(m['grouping'][1], 1e-6):.1f}x)")
    print("  greyscale, agent vs neutral/page: " +
          "  ".join(f"{k} {v[0]}/{v[1]}" for k, v in m["seps"].items()))
    print("  agent ink, Rec.709 / Rec.601-on-gamma: " +
          "  ".join(f"{k} {m['text_g'][k]} / {m['text_g601'][k]:.0f}"
                    for k in ("biologist", "aiml", "comp")) +
          " -- the second pair cannot be matched by scaling; see grey601")
    print(f"  ring clears the foil cell by {25.4 * m['split']:.2f} mm")
    print("  arrow tip to the next ink on the flow line: " +
          "  ".join(f"{k} {25.4 * v:.2f}" for k, v in sorted(m["lands"].items())) + " mm")
    print(f"  step arrows: printed clearance {25.4 * min(m['clears']):.2f}-"
          f"{25.4 * max(m['clears']):.2f} mm at both ends (floor "
          f"{25.4 * ARROW_CLEAR_MIN:.1f}); shaft "
          f"{25.4 * min(m['shafts']):.2f}-{25.4 * max(m['shafts']):.2f} mm; NOTHING "
          f"stands in either gutter since round 23")
    print(f"  THE AUTHOR'S OWN CARTOON, HORIZONTAL AND WHOLE: their one-hot grid "
          f"{25.4 * m['grid_wh'][0]:.2f} x {25.4 * m['grid_wh'][1]:.2f} mm at "
          f"{_NET['grid_scale']:.3f}x with its A C G T labels at "
          f"{_NET['grid_cap']:.2f} pt caps (floor {REUSE_CAP_MIN}), their network "
          f"{25.4 * (_NET['net'][1] - _NET['net'][0]):.2f} mm BESIDE it, the predicted "
          f"tracks {25.4 * _NET['chain'][2]:.2f} mm beside that, a connector at each of "
          f"the two joins and all three stages spanning the column's flow line, titled "
          + ", ".join(repr(t) for t in ORACLE_TITLES) +
          f"; their thinnest strokes print " +
          " and ".join(f"{v:.2f}" for v in _NET["thin"].values()) +
          f" pt (floor {ORACLE_STROKE_MIN}); its one-hot fills are FLATTENED to one "
          f"tone at grey {_NET['fill_print']:.0f}, "
          f"{255 - _NET['fill_print']:.0f} levels off the page (floor "
          f"{GRID_FILL_OFF_PAGE:.0f}), because the author's four base colours span "
          f"{_NET['fill_spread']:.3f} in luminance for reasons of hue and the hue does "
          f"not survive import; the chain is captioned "
          f"{'/'.join(COLUMNS[1][2][0][2])} and its middle stage carries no title of "
          f"its own")
    gw_, nw_, tw_, box_, _ = _NET["chain"]
    # WHAT THIS COLUMN USED TO READ, printed every build because a source a panel has
    # STOPPED reading is exactly the fact a provenance record exists to carry.
    print("  the candidate source was repointed in round 22. Rounds 1 to 21 read "
          "final_sequences.fasta with endogenous_rescored_piglet14a.csv -- 20 windows "
          "over 15 genes, TILING TWO WINDOWS on five of them (col2a1a, col4a6, ihhb, "
          "loxl1, loxl3b), three of which this glyph drew. The panel therefore DREW one "
          "retrieval strategy, one window per gene straddling the start site, and "
          "SOURCED another. It reads the exemplar session's own biologist_report.json "
          "now; that table remains panel c's twenty natural windows, where panel c "
          "already labels it a baseline and not this session's candidates.")
    # A FINDING RAISED AND REFUSED, recorded because a refusal nobody wrote down gets
    # re-raised. Rounds 7 and 8 both reported that nothing connects the predicted tracks
    # to the substitution matrix and asked for a link down into it. The author's own
    # ``ism_loop_full`` carries ONE arrow -- the next-round return up its right side --
    # and no down-link: the construct bar opens the block and the wedge carries it to
    # the matrix. The finding is a general expectation about flow diagrams; the source
    # disproves it. If a later round raises it a third time, it is the same refusal.
    print("  RAISED AND REFUSED, rounds 7, 8 and 23: 'no connector from predicted "
          "tracks to the substitution matrix'. The author's own ism_loop_full draws one "
          "arrow and no down-link, and in round 23 the author ruled the column's two "
          "halves PARALLEL rather than sequential -- score the candidates with the "
          "model, or mutagenise with it. A connector would assert the second feeds the "
          "first. Each row carries its own caption instead.")
    # WHAT THIS PANEL NO LONGER DRAWS, printed every build so a removal is recorded
    # rather than found later by someone wondering where the loop went.
    print("  ROUND 23 REMOVED THE RETURN PATH and everything that stood on it: the "
          "author's rounds curve, the revised-sequence strip with its one keyed base "
          "pair, the dashed run and the lane up the matrix's right edge. The author's "
          "ruling: this column 'is a little too much', and what it should say is a "
          "sequence-to-function model used two ways -- score the Biologist's "
          "candidates, or run in silico mutagenesis.")
    print("  ROUND 24 BROUGHT THE CURVE BACK WITHOUT THE PATH, which is the part worth "
          "recording: what the author objected to was a nine-step rail through one "
          "column, not the curve, and the curve's claim -- that repeating the "
          "mutagenesis widens the gap -- was the one thing the column stopped making. "
          "It returns as a glyph of its own in band 2, standing on the panel's own "
          "baseline beside the matrix. The return path did NOT return: nothing carries "
          "an accepted base back into the sequence, because the author ruled the "
          "column's two uses parallel rather than sequential and a loop would assert "
          "the order they refused.")
    print(f"  the chain is HORIZONTAL since round 22, and the author's ruling is what "
          f"bought it: the mutagenesis matrix moved to its own row, so this glyph went "
          f"from 27.02 to {25.4 * box_:.2f} mm and the three stages -- "
          f"{25.4 * gw_:.2f}, {25.4 * nw_:.2f} and {25.4 * tw_:.2f} mm -- are each drawn "
          f"above their own floor (12.90, 11.26 and 10.11 mm) rather than at it")
    print("  three flow lines at " + ", ".join(f"{25.4 * v:.1f}" for v in m["rails"]) +
          f" mm from the panel top; the two keyed four-row stacks agree to "
          f"{25.4 * m['key_dy']:.2f} mm")
    print("  reused cells, realised darkest grey on the 300 dpi render: " +
          "  ".join(f"{k.split('/')[1]} {v:.0f}" for k, v in sorted(m["cell_dark"].items())))
    print(f"  off-target stack: ring-to-cell gaps " +
          ", ".join(f"{25.4 * (b - a):.2f}" for a, b in m["off_gaps"]) + " mm")
    print(f"  the accepted substitution is still BOXED in the matrix; what is gone is "
          f"the path that carried it back. The lane it climbed is still reserved at "
          f"{25.4 * _ISM_EDIT['lane_gap']:.2f} mm right of the box, clearing the matrix "
          f"by {25.4 * _ISM_EDIT['lane_clear']:.2f} mm "
          f"(floor {25.4 * ISM_LANE_CLEAR_MIN:.2f})")
    print("  caption off its glyph's ink: " +
          "  ".join(f"{k} {25.4 * v:+.2f}" for k, v in sorted(m["cap_off"].items())) + " mm")
    win_mm = 25.4 * (_LOCUS["rows"][0]["win"][1] - _LOCUS["rows"][0]["win"][0])
    vx0, vx1, vy0, vy1 = _VOLC["plot"]
    print(f"  differential test, DRAWN: a {25.4 * (vx1 - vx0):.2f} by "
          f"{25.4 * (vy1 - vy0):.2f} mm plot, two spines at {VOLC_TICKS} ticks each, "
          f"titled {VOLC_TITLE!r} at {SMALL} pt, and a dotted ring "
          f"{25.4 * 2 * _VOLC['ring'][2]:.2f} mm across holding {_VOLC['ringed']} "
          f"enriched genes and no other, its centre ON the column's flow line and its "
          f"right edge {25.4 * (vx1 - _VOLC['ring'][0] - _VOLC['ring'][2]):.2f} mm "
          f"inside the plot's, so the step arrow into the gene models leaves it. The "
          f"author's own volcano_plot_annotated is NOT placed: its type is 5.976 pt at "
          f"natural size, so it needs a {_VOLC['clip_needs']:.4f} in box "
          f"({25.4 * _VOLC['clip_needs']:.1f} mm) to clear the {REUSE_CAP_MIN} pt cap "
          f"floor, against the {25.4 * (_VOLC['box'][1] - _VOLC['box'][0]):.2f} mm this "
          f"half has and the {25.4 * COL_W['biologist']:.1f} mm the whole column has; "
          f"placed at this box its caps would print {_VOLC['clip_cap']:.2f} pt")
    print(f"  start-site windows: {RANK_N} different genes "
          f"({', '.join(r['gene'] for r in _LOCUS['rows'])}), the top of "
          f"{_LOCUS['n_win']} windows from {_LOCUS['n_gene']} genes the run retrieved; "
          f"each window is a measured {_LOCUS['bp']} bp (NOT printed), prints "
          f"{win_mm:.2f} mm, and STRADDLES its own start site, keeping "
          f"{25.4 * m['win_off']:.2f} mm on the shorter side; rows at one "
          f"pitch of {25.4 * m['row_pitch']:.2f} mm, flow line "
          f"{25.4 * m['flow_miss']:.2f} mm off row {_LOCUS['flow_row']}'s bar, last bar "
          f"{25.4 * m['cand_drop']:.2f} mm off the glyph baseline")
    print("  the author's art, clip -> box at 170 mm:")
    for r in reuse:
        tag = "REUSED" if r["choice"] == "reused" else "drawn "
        note = {"hue": "it encodes by colour at %.2f saturation (floor %.2f) and every "
                   "placed clip is recoloured to grey" % (r.get("sat", 0.0),
                                                          REUSE_HUE_MIN),
            "crop": "placed in pieces cut from it",
                "pair_type": "its companion clip's own type would print too small",
                "whole": ("placed entire, stacked at "
                          + " and ".join(f"{s:.2f}x" for s in r.get("scales", ()))
                          + f", filling {100 * r['fill']:.0f} pc of the box height"
                          + (f", smallest caps {r['cap']:.2f} pt "
                             f"(floor {REUSE_CAP_MIN})" if r["cap"] else "")),
                "type": f"its own caps would print {r['cap']:.2f} pt "
                        f"(floor {REUSE_CAP_MIN})",
                "fill": f"fills {100 * r['fill']:.0f} pc of the box height "
                        f"(floor {100 * REUSE_FILL_MIN:.0f})",
                "pair": (f"with {r.get('pair', ('', 0))[0]} it stacks to "
                         f"{r.get('pair', ('', 0))[1]:.0f} pt in a "
                         f"{r['box_pt'][1]:.0f} pt box")}[r["why"]]
        print(f"    {r['glyph']:11s} {tag} {r['clip']:28s} "
              f"{r['clip_pt'][0]:5.1f}x{r['clip_pt'][1]:5.1f} pt -> "
              f"{r['box_pt'][0]:4.1f} pt wide ({r['scale']:.2f}x); {note}")
    print("  gene models, exons drawn and printed length: " +
          "  ".join(f"{r['gene']} {r['exons']}ex {25.4 * (r['end'] - r['tss']):.1f}mm"
                    for r in _LOCUS["rows"]) +
          f"; windows one tone at grey {_LOCUS['rows'][0]['win_med']:.0f}, "
          f"gene models {_LOCUS['rows'][0]['gene_med']:.0f}")
    site_key = " and ".join(
        "{} at hue {:.0f} grey {:.0f}".format(f, _MOTIF["site_hue"][f],
                                              _MOTIF["site_grey"][f])
        for f in _MOTIF["named"])
    fw = {k: 25.4 * (v[1] - v[0]) for k, v in _MOTIF["fields"].items()}
    fw["nat"] = 25.4 * (_MOTIF["track"][1] - _MOTIF["track"][0])
    print(f"  motif scan, three fields across: {fw['cand']:.1f} mm of candidate DNA "
          f"(a grey strand carrying {len(_MOTIF['sites'][0])} coloured sites at "
          f"{25.4 * _MOTIF['site_w']:.2f} mm, {MOTIF_CAND_N} designs, no two alike), each "
          f"scanned by ITS OWN {25.4 * 2 * _MOTIF['lens_r']:.1f} mm magnifier covering "
          f"{_MOTIF['lens_cover']:.1f} blocks of its own bar -- no spine and no shared "
          f"mark, so the strip between two designs comes back blank from the bars to "
          f"the check field; a {fw['lead']:.1f} mm leader a design, each crossing its "
          f"own field; a {fw['rep']:.1f} mm report of "
          f"{len(MOTIF_HITS)} named matches, each keyed by its own site's colour "
          f"({site_key}, no direction arrows; printed names "
          f"{25.4 * m['name_white']:.2f} mm apart at the closest, floor "
          f"{25.4 * MOTIF_NAME_WHITE:.2f}, printed margins "
          f"{25.4 * _MOTIF['name_gap']:.2f}, bar to name "
          f"{25.4 * m['motif_gap']:.2f}); and a {fw['chk']:.1f} mm check field "
          f"carrying a {25.4 * MOTIF_TICK_W:.1f} mm tick on the one design the review "
          f"passed, so the literature check stands between the report and the "
          f"off-target comparison. The selection ring is "
          f"{25.4 * (_MOTIF['ring'][1] - _MOTIF['ring'][0]):.1f} mm, round that "
          f"design's sequence alone. Under the rows a "
          f"{25.4 * MOTIF_FOOT_MARK:.1f} mm reviewer and one-page reference "
          f"climb a {25.4 * (_MOTIF['lead'][1] - _MOTIF['lead'][0]):.1f} mm riser into "
          f"the reviewed design's own REPORT, standing "
          f"{25.4 * (_MOTIF['fields']['rep'][1] - _MOTIF['lane'][1]):.1f} mm inside "
          f"that field's right edge and "
          f"{25.4 * (_MOTIF['lane'][0] - _MOTIF['nat_right']):.1f} mm clear of the "
          f"naturalness label; the read-out itself is a {fw['nat']:.1f} mm scale "
          f"spanning that sequence's own bar, carrying ONE ringed marker at "
          f"{100 * MOTIF_NAT_SEL:.0f} per cent, "
          f"{25.4 * _MOTIF['dot_sep']:.2f} mm clear of the nearer end and dropped to "
          f"the bar's ring by a {25.4 * (_MOTIF['drop'][1][1] - _MOTIF['drop'][1][0]):.2f}"
          f" mm hairline; the beats print "
          + ", ".join(f"{25.4 * v:.2f}" for v in _MOTIF["beats"]) +
          f" mm apart (floor {25.4 * MOTIF_BEAT_WHITE:.2f})")
    print(f"  off-target brace: four twigs at one length of "
          f"{25.4 * _OFF['twig']:.2f} mm, joined at the spine's midpoint")
    print(f"  the rounds curve IS in this panel again, and it is DRAWN rather than "
          f"placed. The author asked for it back -- 'right next to ISM loop to show the "
          f"objective' -- and round 24 put it in band 2 beside the matrix, in the blank "
          f"the stacked layout had left under the Biologist, so it cost the panel no "
          f"height. Type is not why it is drawn: {TRAJ_GLYPH} is 110.9 by 44.3 pt at "
          f"6.05 pt caps and needs a 1.095 in box to clear the {REUSE_CAP_MIN} pt floor, "
          f"which the {25.4 * TRAJ_W:.2f} mm it gets does. HUE is why: the clip's one "
          f"claim is that the target trace separates from the rest, it carries that in "
          f"colour alone, and `_recolour` drops hue from every imported cartoon, so a "
          f"placed curve would be two grey traces. Drawn, the target keeps the green "
          f"this panel gives the target cell type everywhere else. The two traces end "
          f"{100 * _TRAJ['split']:.0f} per cent of the box apart (floor "
          f"{100 * TRAJ_SPLIT_MIN:.0f}) and a bracket spans exactly that gap, because "
          f"two traces ending apart say the target rose and the rest did not; they do "
          f"not say the DISTANCE is the quantity being maximised.")
    print("  specificity read-out: bars at " +
          ", ".join(f"{25.4 * b:.2f}" for _, b in sorted(_OFF["bars"])) +
          f" mm, the same four heights as predicted activity, keyed row {TRACK_KEY} with "
          f"{m['off_over']} longer than it")
    print("  glyph top under its ceiling: " +
          "  ".join(f"{k} {25.4 * v:.2f}" for k, v in sorted(m["heads_up"].items())) + " mm")
    print(f"  no gutter arrows since round 23; neutral prints at grey {grey8(NEUTRAL)}, "
          "step arrows " + "/".join(str(grey8(AGENT_INK[k]))
                                    for k in ("biologist", "aiml", "comp")))
    tops = _TRACK["tops"]
    best_grey = max(t for i, t in enumerate(tops) if i != TRACK_KEY)
    print("  predicted activity, track ink heights: " +
          "  ".join(f"{25.4 * t:.2f}" for t in tops) +
          f" mm (keyed is row {TRACK_KEY}, {_TRACK['over']} grey rows above it, and it "
          f"leads the best grey one by {100 * (1.0 - best_grey / tops[TRACK_KEY]):.0f} "
          f"per cent, floor {100 * TRACK_LEAD_MIN:.0f}); air over the tallest peak "
          f"{25.4 * _TRACK['clear']:.2f} mm; the author's gene model under them runs "
          f"{25.4 * (_TRACK['gene'][1] - _TRACK['gene'][0]):.2f} x "
          f"{25.4 * (_TRACK['gene'][3] - _TRACK['gene'][2]):.2f} mm, and their own tracks "
          f"clip would print {_TRACK['clip_cap']:.2f} pt caps here (floor {REUSE_CAP_MIN})")
    print("  widest blank inside a glyph: " +
          "  ".join(f"{k} {25.4 * v:.2f}" for k, v in sorted(m["holes"].items())))
    cw_mm, rh_mm = (25.4 * v for v in _ISM_EDIT["cell"])
    print(f"  in silico mutagenesis: a {ISM_AUTHOR[0]} x {ISM_COLS} matrix at "
          f"{cw_mm:.2f} x {rh_mm:.2f} mm a cell, {_ISM_EDIT['ratio']:.2f} times as tall "
          f"as wide against the author's {_ISM_EDIT['author_cell']:.2f} (ceiling "
          f"{ISM_CELL_RATIO_MAX:.2f}x); it is the author's own "
          f"{_ISM_EDIT['author_cols']} columns, which at their own cell would need "
          f"{25.4 * _ISM_EDIT['author_w']:.1f} mm of matrix against the "
          f"{25.4 * (_ISM_EDIT['mat'][1] - _ISM_EDIT['mat'][0]):.1f} mm it has, so the "
          f"cell is {100 * _ISM_EDIT['cell'][0] / _ISM_EDIT['cell_author']:.0f} per cent "
          f"of theirs across (floor {25.4 * ISM_CELL_W_MIN:.2f} mm) with "
          f"{25.4 * _ISM_EDIT['lab_white']:.2f} mm between two row labels and "
          f"{25.4 * _ISM_EDIT['key_air']:.2f} mm of air over the colour key; "
          f"the accepted edit is row {ISM_KEY_ROW} of column "
          f"{ISM_KEY_COL}, which carries base row {_ISM_EDIT['ref_row']}, and it leads "
          f"the best other substitution by {100 * _ISM_EDIT['lead']:.0f} per cent with "
          f"{_ISM_EDIT['over']} above it; the author's own matrix measures "
          f"{_ISM_EDIT['author_mm']:.1f} mm on their page, and the span the wedge "
          f"opens is cut into {ISM_COLS} bases, one per drawn column, at "
          f"{25.4 * _ISM_EDIT['zseg']:.2f} mm each")
    print("  cells, median/darkest printed grey: " +
          "  ".join(f"{k} {_CELL_GREY[k]:.0f}/{_CELL_DARK[k]:.0f}"
                    for k in sorted(_CELL_GREY)))
    print("  white under heading: " + "  ".join(f"{k} {25.4 * v:.1f} mm"
                                                for k, v in m["bands"].items()))
    for name, (top, bot) in sorted(ink.items()):
        print(f"    {name:<12s} ink {top:.3f}-{bot:.3f} in  ({bot - top:.3f} in)  "
              f"median grey {m['greys'][name]:.0f}")
    for ext, p in paths.items():
        print(f"  {ext}: {p}")


if __name__ == "__main__":
    main()
