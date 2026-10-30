"""Figure 1, panel a: how the AgenticCRE agent is built.

One request goes in and one report comes out. In between an orchestrator clarifies the
request with the user, calls three domain-expert sub-agents in a fixed order, and
assembles what they write. A knowledge harness constrains all of it, which is why the
harness is the container's floor and carries nothing on it but the two words that name it.

The architecture drawn here is the one in
``docs/architecture/agent-architecture-as-implemented-2026-06-24.md``.

How much page the panel is allowed to take
-------------------------------------------
Round 14 ran 6.693 x 1.695 in for five blocks, eight arrows, two lanes and a band. The
author's standing complaint is that the area does not match the information, and the
measurements agreed: the four role boxes held 26% of the image for six words and four
icons, and a 5.888 x 0.165 in strip of flat grey -- 8.6% of the panel -- carried the two
words "knowledge harness".

Three cuts, in the order they pay:

* The chip's two lines became one. A role chip holds one glyph and one name, and stacking
  them cost the glyph's height PLUS the name's PLUS the air between. They stand side by
  side on the chip's own centre line now, so the chip is as deep as its glyph and its
  padding and nothing else: ``ROW_H`` is ``2 * (CHIP_PAD + GLYPH_INK_HALF)``, 9.77 mm
  against round 14's 15.24.
* The harness band lost its FILL. What the band claims is one floor under all four boxes,
  and two full-width rules plus the name at the left end claim it with a hundredth of the
  ink. The strip is also cut to hug its own type: ``BAND_H`` is the type's drawn height
  plus ``BAND_CLEAR`` on each side, derived rather than chosen.
* The two revise lanes moved from 5.97 mm apart to ``LOOP_SEP``, and the panel's top
  margin came down to its bottom one. See ``LOOP_SEP_MAX``.

The panel is 1.33 in, 21% shorter. What stops it going further is written down rather
than left to be re-asked: the glyph family's 7.2 mm height is pinned by the motif glyph's
end stubs (``MOTIF_STUB_MM``), the report card's depth is pinned by the open arrowhead on
the shortest report drop (``CARD_H``), and the revise loop needs two horizontal corridors
because it runs comp biologist -> hub -> AI/ML and one corridor cannot carry both
directions over the same stretch of x.

The container's border was asked the same question and kept. It is not a second statement
of the band's: the band says the harness is the floor under all four boxes, and the border
is the only mark that puts the PERSON outside the thing the harness governs. Dropping it
buys 1.1 mm and costs that boundary.

Who calls whom, and who reads whose file
----------------------------------------
§4.1 is a fixed pipeline in which the ORCHESTRATOR issues all three ``Task`` calls, as
Steps 2, 3 and 4, and §4.3 says every report comes back to it through disk. No sub-agent
calls another. Rounds 1 to 11 drew the row as three identical arrows, orchestrator to
biologist to AI/ML to comp biologist, which says the Biologist dispatches the AI/ML
Scientist. The panel then contradicted itself, because the re-delegation of §4.4 ran from
the hub straight onto the AI/ML chip: the hub could reach that role on a revise and not on
the first pass.

The hub's dispatch is now ONE comb. A spine leaves the hub's top edge and one numbered leg
arrowheads on each of the three chips, so the hub reaches all three and the numerals 1, 2,
3 carry the order, which is the only thing the row of arrows ever carried truthfully.

The spine BREAKS for each numeral. Round 12 drew it unbroken, with three legs matching in
weight, length, grey and landing position, and set the numerals inside the chips at 1.5 mm
and 3.4:1 against their own fills. That is the standard picture of one caller firing three
workers at once, and the order it had to be read against was the faintest type in the
panel: weighted by run length times darkness, the fan-out carried about nine times the ink
of the sequence. A reader concluded the three sub-agents run in parallel, which is the one
machine the spec forbids at its line 36, and took the numerals for the reporting order.

A line broken three times is not a fan-out, because the eye has to travel it, and what it
meets before each leg drops is that leg's number. The numerals come up to the row's own
7 pt and stand on page white, where the dispatch ink prints 5.1:1 against the 3.4:1 it
managed on a chip fill. The break is the panel's own idiom: ``labelled_lane`` already sets
the revise label into its lane the same way.

What is left in the row is the thing §4.3 draws as a chain:
``biologist_report.json -> ml_prediction_report.json -> interpretation_report.json``. Each
role reads the file the previous role wrote. That is a file moving, not work being
dispatched, so it takes the report family's ink and head: see below.

Three families of arrow, because there are three relations
-----------------------------------------------------------
Round 11 drew a delegation, a peer hand-off and a report-out with one glyph: 0.6 pt, grey
110, a 1.02 mm filled head. A reader could not tell a delegation from a file write. The
panel now draws three:

* DISPATCH, grey 110 at 0.6 pt with a FILLED head. Only the hub draws it, and it means
  work is handed to a role.
* REVISE, grey 100 at 0.85 pt, DASHED, with an open head. Two lanes, one circuit.
* REPORT, grey 145 at 0.6 pt with the same open head: the two report files in the row,
  the three drops onto the return lane, the lane, and the leg into the user.

The three print 16 and 35 levels apart and stand 31 and 62 sRGB units apart under the
deuteranope simulation, so none of the three separations depends on colour.

TWO head shapes carry three families, and that is deliberate. Round 12 drew three, and
measured the exception's at 2.03 mm against a dispatch head's 1.06 and the report drops'
at 2.37 mm on a 2.20 mm run: the two families that carry no delegation carried the panel's
two largest arrowheads, and the widest of them read as a chevron. An open head only stays
open while the white between a wing and the shaft survives the press, that white is the
head's size minus its own stroke, and at 0.35 mm of surviving white there is no room on
this page for a third head shape. So the open head is 1.42 mm, it is drawn at ``ARROW_LW``
rather than at the lane's 0.9 pt, and it means one thing: something written and read. A
blocking issue is one of those -- ``has_blocking_issues`` is a field in a file -- so the
revise lane takes it, and the dash, the weight and the 16-level step are what mark the
lane as the exception.

The head shape is the WEAKEST of those channels at 170 mm and the build says so: it
measures the printed white and reports how much of each head's length keeps it. The two
channels a reader can rely on here are the printed step and the drawn weight.

The frame is not one of the three. Round 12 drew the container's border, the band's top
rule and every mark in the report family at one grey on one weight, and the border is what
puts the user outside the harness. It is a frame, so it goes a step lighter at grey 178 on
a 0.4 pt line and the flow keeps the weight.

Two gates, because §6 lists two
--------------------------------
``clarify_at_start`` asks four questions before anything runs. ``confirm_design_plan``
(default True) puts a filled plan table in front of the user, Proceed or Modify, before
any HIGH-risk optimization, capped at two rounds. Rounds 1 to 11 drew the first and not
the second, so the panel said the user speaks once and then only receives a report, which
is an autonomous run after the first question. The second gate is the same balloon with a
drawn tick in it.

Both balloons stand on the hub's own top edge, side by side, in the order §6 fires them.

Round 12 hung the tick off the dispatch spine, between leg 1 and the leg that optimizes,
on the argument that this is where §6 fires it. That put a human gate 80 mm from the only
drawing of a human in the panel, on a line that touches no agent box, with no mark tying
the two together. The "?" balloon is legible because it stands on the hub's top edge, 11 mm
from the user and over the line the two talk on; the tick, on a dispatch line 80 mm away
and over no box, read as the system approving its own dispatch. The panel then drew an
autonomous approval exactly where the code puts a person, which is the failure the second
balloon was added to repair.

A gate is a gate because a human answers it. One mark in this panel touches the human, and
both gates are on it. The caption carries the timing: the tick fires before the HIGH-risk
optimization.

The line between the user and the hub carries no arrowhead at all. Round 12 gave it the
dispatch family's filled head at both ends, on the argument that two heads make a
conversation. The panel's key says a filled head means the hub hands work to a role and
that only the hub draws it, so one of those heads pointed at a person who is not a role
and the other was drawn BY the person into the hub. The two balloons standing over that
line are what carry the direction of speech.

Who writes the report
---------------------
§4.4: ``_assemble_master_report()`` (``agent.py:1654``) reads the THREE role JSONs and the
orchestrator contributes ``summary_markdown``; §4.1 Step 5 puts the assembly inside the
orchestrator. An earlier round of this panel ran the return lane out of the comp
biologist's chip straight past the orchestrator to the user, which said the last sub-agent
writes and hands over the report. It does not. The report card now sits directly under the
orchestrator, at the orchestrator's own width, fed from above by the orchestrator and from
the right by a lane that collects a drop from each of the three roles.

Who re-delegates after a blocking issue, and who re-runs
---------------------------------------------------------
§4.4 again: when ``interpretation_report.has_blocking_issues`` fires, the ORCHESTRATOR
re-delegates, and it re-delegates AI/ML and comp biologist only. Both halves of that
sentence took a round to draw.

Rounds 1 to 5 drew the revise lane as a peer-to-peer handback from the comp biologist
straight onto the AI/ML chip, which bypasses the hub and is a machine the code does not
build. Round 6 landed the lane on the hub and then let the forward arrows already in the
row carry the re-run, which says the biologist re-runs too. Rounds 7 to 11 ran a SECOND
lane out of the hub onto the AI/ML chip, because the hub had no other way to reach that
role: the row's forward arrows had been drawn as the dispatch.

Why both lanes are dashed and why they turn around on the hub's own edge
-------------------------------------------------------------------------
Round 14 drew the inbound lane dashed and the OUTBOUND one solid, on the argument that an
issue is reported and work is sent. An independent reviewer traced that solid lane, saw it
rise off the orchestrator, fly over the Biologist and land on the AI/ML Scientist with a
downward head, and read a forward shortcut that skips a role. That is the worst thing a
line can do in this panel: it is the parallel-dispatch misreading back again, drawn by the
one mark that exists to deny it.

The dash was the only channel separating a revise lane from the row's own flow, and it had
been spent on separating the two revise lanes from each other -- which nothing needed,
because they already differ in height, in label, in length and in which way their heads
point. Both lanes take the dash now. The row's flow is solid, the loop is dashed, and a
reader sorting the panel's lines into "what runs" and "what re-runs" has one channel that
answers it everywhere.

The two lanes also turn around on the hub's top edge rather than standing apart on it.
``REDELEG_X`` and ``RESTART_X`` are ``HAIRPIN`` apart, so the inbound lane drops onto the
edge and the outbound one rises off it 2.3 mm along: a narrow U against the hub's border,
which is what a path doubling back looks like. The circuit a reader traces is comp
biologist, back to the hub, out again to the AI/ML Scientist, and the only way to enter it
is from the comp biologist's end.

Nothing in the panel crosses anything: the inbound lane's riser comes down LEFT of where
the outbound lane's goes up, so the outbound lane's horizontal run never reaches it.

The lane says what FIRES the loop, in two words, and the caption says what the loop then
does. Round 12 ran the whole sentence on it: "blocking issue: re-run 2-3, max 2 rounds",
37.8 mm of type and 7 of the panel's 21 drawn words, carrying three separate claims. Its
"re-run 2-3" reads first as "re-run two to three times" and sits four words from "max 2
rounds" in the same string, and its intended reading needs a reader to go and find the
comb's numerals. The caption now carries which roles re-run and how often, where a
sentence can be written out: the orchestrator re-delegates the AI/ML Research Scientist
and the Computational Biologist, capped at two rounds, from §4.4.

A first draft of round 12 split the sentence the other way, setting "re-run 2-3" into the
comb's own spine, and that failed in a way worth recording: the comb's only words were
then the exception to it, so the hub's first-pass dispatch read as the revise path. The
spine carries no sentence, and the numerals do the work.

The label straddles the gap between the two chips the loop re-runs and stands over the
Biologist not at all, which is the rule round 10 broke: it straddled the nearest gap
instead of the right one, and put 40% of a re-run label over the one role §4.4 never
re-runs.

Why the revise lanes are no longer the comp biologist's colour
---------------------------------------------------------------
Rounds 7 and 8 drew both lanes in a deepened cut of the comp hue, on the argument that the
comp biologist is what raises the blocking issue. Two measurements killed that argument.

* The hue named the wrong chip in a greyscale print. The lane printed at grey 116 while
  the comp edge printed at 147 and the AI/ML edge at 109, so a reader matching the lane to
  a chip in black and white matched it to the middle one. Solving the three chip edges to
  one printed grey (below) closes the question for good: all three edges now print at 139,
  so no lane colour can name a role in greyscale.
* At 0.5 pt in a quiet grey, the solid outbound lane was the SAME mark as a plain hand-off
  arrow: a 15.8-level printed step on a 0.18 mm line, 20.5 apart under the deuteranope
  simulation, under the panel's own DEUT_MIN. A black-and-white reader traced the hub to
  the Biologist and to the AI/ML Scientist and read a parallel dispatch, which is the one
  machine the spec forbids.

So the lanes drop the hue claim and take three channels a greyscale print keeps: weight, a
dash on the inbound lane, and an OPEN arrowhead that no other mark in the panel uses. The
roles are named by the endpoints instead, which is where the claim was always carried: the
inbound lane stands on the comp biologist's own top edge and the outbound lane lands on
the AI/ML chip.

How heavy the loop is allowed to be
------------------------------------
Round 10 gave the lanes the panel's text ink as well, grey 35 on a 0.34 mm line, and left
the chain at ``STRUCT["arrow"]``, grey 132 on a 0.25 mm line. Over about 155 mm of run the
exception to the chain then carried roughly five times the chain's weight per unit of
length, and at 170 mm the first marks a reader found were two near-black rules across the
top band. The sequence of three is what the panel exists to show.

The loop already has three separators the chain does not. It does not also need the
darkest ink, so the lane moves to grey 85 and the chain comes up to grey 110 at 0.6 pt.
``REVISE_STEP`` still passes at 25 levels against its floor of 10, and the build asserts
the ratio itself: the loop reads 1.8x the chain per unit of run, inside a band of 1.3 to
2.2. Under 1.3 it stops marking an exception; over 2.2 it leads the panel.

Per unit of run is half the question. Round 11 passed that band at 1.9x and still led the
panel, because the loop ran 191 mm of lane against the chain's 17.5 mm of arrow: twenty
times the ink over the whole page. The comb fixes most of that by itself, since the hub's
dispatch now runs 104 mm rather than 17.5, and the build measures the TOTAL off the drawn
geometry as well: 92 mm of lane against 104 mm of comb, 1.6x, cap 2.5.

The hub's border went the same way. ``AGENT["orchestrator"]`` is pure black, and a 0.65 pt
border at grey 0 around the widest box in the row was the only pure black in the panel and
35 levels darker than every word in it. The hub holds no key colour, so it is solved to the
panel's own text ink, and the build asserts that no mark the panel chooses a colour for
prints darker than its type. The panel LETTER is the exception and is not this panel's to
set: ``agstyle.panel_letter`` prints it at grey 0 in all three panels.

Where the three-colour key lives, and why it is not the fill tone
------------------------------------------------------------------
The spec asked for chip fills stepped in printed grey (192 / 209 / 227) so a black-and-
white run could tell the three roles apart by tone. Panel a cannot carry that key, because
its two neighbours carry a different one and the reader has to carry ONE mapping down the
figure:

* ``panel_fig1b.py:935`` asserts the three column heading MARKS are three distinct shapes
  and its docstring states outright that it "makes no claim that the three agent colours
  separate from each other in grey": the locked hues print at 139 / 109 / 147, so the
  biologist and the comp biologist stand 8 levels apart and no tint of them can be ranked
  without ranking the hues.
* ``panel_fig1c.py:617`` asserts the OPPOSITE of a tone ramp: its four role chips must
  print inside 3 greyscale levels, because at one tint the orchestrator came out 7 levels
  dark and the strip read as a ranking the run does not carry.

So the key channel here is the GLYPH SHAPE, and the same three shapes carry it in panel c
(``ROLE_GLYPH``: cell, network, motif). This panel therefore equalises the three fills
rather than ramping them, and the build asserts the channel it actually uses: three
distinct shapes, three glyph inks each standing clear of the fill they sit on, and three
fills carrying NO tone rank. The caption states that the greyscale key is shape.

The three fills print at 213, 213 and 213. Rounds 5 to 12 equalised them on CIELAB
distance from white alone, which is the quantity a filled area is read by, and they came
out 220 / 213 / 214: a 7.7-level spread against a cap of 8, so in a greyscale run the
Biologist's chip was visibly the lightest of three boxes this panel calls peers, and panel
c was already holding its four role chips inside 3 levels. Solving on printed grey alone
is what an earlier round tried and it moved the rank onto chroma.

Both hold together. In CIELAB the distance from white is ``(100 - L)`` and the chroma in
quadrature, so fixing the distance AND the lightness fixes the chroma too and leaves only
the hue angle free. ``fill_for`` bisects on how far the hue is muted, because less chroma
at a fixed distance has to be paid for in lightness, and the common target is derived
rather than chosen: at one distance a hue is at its lightest unmuted, so the target is the
darkest of the three unmuted solves and the other two mute down to meet it.

The EDGES carried the rank the fill rule exists to kill
--------------------------------------------------------
Round 8 held the three fills to 7 printed levels and left the edges at the pure hues,
which print at 139 / 109 / 147: a 38-level spread on a 0.65 pt line that runs 92 mm around
each chip, about 21 mm2 of ink apiece. In a greyscale run the AI/ML chip was the darkest
box in a row of three peers. ``at_grey`` now solves each edge to ONE printed grey, the
median of the three pure hues' own greys, so the biologist's edge does not move at all and
the other two meet it. The three edges still stand 40 sRGB units apart for a deuteranope,
well over ``DEUT_MIN``, because a deuteranope reads these hues on the blue-yellow axis and
that axis survives equal luminance.

Why the chip glyphs are drawn at matched ink AREA
--------------------------------------------------
Round 5 equalised the three fills to within 0.5 CIELAB and then let the glyphs put the
rank straight back: the motif's three SOLID bars measured 22.4 mm2 of ink against the
network's 10.3 and the cell's 8.6, so the last chip in a left-to-right chain was the
heaviest mark in the row. Ink half-height, which is what the build asserted, could not see
it. The motif's bars are now white-filled and stroked like every other shape in the
family, and the build measures printed ink area off the rendered canvas and holds the
three chips to one figure.

Why the glyph is the darkest mark on its chip
---------------------------------------------
The three chip glyphs are what the team asked for in place of text, and in an earlier
round they were the faintest marks in the panel: the pure agent colour on its own tint
measures about 2:1, while the black "?" balloon beside them sat at 21:1. A chip now keeps
the pure hue on its EDGE and takes a deepened cut of the same hue for its glyph, solved
per chip so the glyph clears 4.6:1 against the fill it sits on.

One routing idiom, used by every lane
--------------------------------------
Every lane in the panel is orthogonal: a square stub off an edge, a straight run, a square
drop onto the target. The revise loop was an arc in an earlier round and it left the comp
biologist's top edge at about 8 degrees, so for 5.8 mm it doubled that chip's own border
instead of reading as an arrow.

Where a lane crosses the container's border, the border breaks. That border is what puts
the user outside the harness, so an unbroken four-way crossing would offer a reader a
junction where the panel means a pass-through, and the claim goes with it.

What the harness band stopped carrying
----------------------------------------
Rounds 5 to 9 set the harness's three contents on the band, and every arrangement of them
failed in the same way. Three noun phrases are about 65 mm of type under a 150 mm floor
that spans four boxes, so the type covers two boxes and leaves two bare. Round 9 centred
the run and shipped exactly that: "knowledge harness" stood inside the Biologist's column,
the three contents stood over the AI/ML chip, and the orchestrator and the comp biologist
had no band ink under them at all. The picture said the harness governs two of the four
roles, which is the claim the band exists to deny.

The type cannot be stretched out of the problem either. Spreading tab plus contents across
143 mm needs about 28 mm between the four blocks, which is three quarters of the chip
pitch, and four blocks on that pitch under four boxes is the "this chip = this prior"
inversion the spec forbids at line 62.

So the band carries its own name and nothing else, left-packed at the container's padding,
and the caption carries the contents. A name at the left end of a band is read as the
band's name, and there is no second phrase for a reader to pair with a chip.

The FILL is gone. Rounds 10 to 14 argued the fill was the claim -- one floor, the
container's full width, under every box -- and spent three rounds solving its grey, from
243 to 237 to 225 to 219, so that the weakest structural mark in the panel would survive a
photocopy. What none of those rounds measured is what the mark cost: 5.888 x 0.165 in of
flat tone, 8.6% of the panel, carrying two words and a 36-level step. Two full-width rules
carry the same claim. They run under all four boxes, they print at 2.52:1 rather than
1.38:1, and between them they draw 0.3% of the area the fill drew.

What the strip is, then, is the two words and the air around them, so its depth is derived
from the type: ``BAND_H`` is the name's drawn ink height plus ``BAND_CLEAR`` above and
below. ``BAND_TOP`` and ``FRAME_BOT`` both carry a ``BAND_RULE_LW`` rule, and the build
measures the type's clearance off the rendered canvas rather than off the arithmetic.

Why the motif glyph is blocks on a sequence and not bars on a baseline
------------------------------------------------------------------------
Round 9 drew the comp biologist's glyph as three white bars of three heights standing on a
ticked rule. At 170 mm print that is a bar chart with an axis, the unequal heights invite
a reader to compare them as values, and the role the glyph names is motif scanning rather
than quantifying. The ticks were added in round 8 to stop the rule reading as a baseline
and they did the opposite: a row of ticks under a row of bars is what an axis looks like.

The glyph is now the shape panel c already draws for this role (``panel_fig1c.py``,
``glyph_motif``): a sequence rule carrying hit blocks that rest on it and hang under it.
Every block is one depth, and position and length are what differ, because a motif hit has
a position and an extent on a sequence and no height. Two blocks stack where they overlap,
which is how a packed annotation track resolves a collision and is one more thing a bar
chart never does. Panel b draws the same scan at full size and its blocks are rectangles
on tracks around one sequence, so one shape now names this role in all three panels.

Round 10 drew that shape with the stack 0.74 mm apart on a 1.37 mm block, 54% of the
depth, and the two outer blocks floated clear of the ones they are meant to pack against:
four loose rectangles. Packing them is not enough on its own. Pulling every hit toward the
middle, which is what buys bare rule at the ends, piles all four on one x, and four blocks
on one x print as a brick wall with a line through it however tight the gap; left-aligning
a stacked pair prints as one tall box divided in half. Both were drawn and looked at.

What makes a scan look like a scan is four hits at four POSITIONS. One block rests on the
rule at the left and one hangs under it at the right, each with a partner stacked outside
it over the part where they collide, and 2.0 mm of bare sequence shows past the outermost
edge at each end. Three measured caps hold it there: the end stubs, how much of the rule
carries a block on both sides at once (1.13 mm, against round 10's 2.59), and how much of
a hit its stacked partner may cover (0.39 and 0.44, against round 10's 0.64 and the brick
wall's 0.82). ``MOTIF_AR`` drops from 2.0 to 1.8 because the three cannot all hold at 2.0:
the family's ink height fixes a block at 1.62 mm deep, and at 2.0 every hit is 3.25 mm of
an 8.84 mm rule. A hit prints 2.95 x 1.62 mm, which no reader takes for a square.

Where the panel's left edge stands
-----------------------------------
The three Figure 1 panels stack into one column, so the leftmost ink of each has to start
on one line. Panel b's letter ink lands 0.76 mm in and panel c's content ink 1.36 mm in;
panel a's letter was at 1.69 mm and its user stencil at 2.07 mm. The left margin is
therefore its own number, ``M_L``, set 0.71 mm inside the right margin, and the panel
letter takes panel b's own x. ``main`` measures both off the rendered canvas.

That move was made in round 11. The siblings' own renders now read 0.76 / 1.10 (panel b)
and 0.17 / 1.44 (panel c), so the content target is the midpoint of 1.10 and 1.44, and
``M_L`` moves 0.17 mm left to put this panel's content ink on 1.27 mm. Its letter ink
stands at 0.68 mm, between the siblings' 0.76 and 0.17.

The review notes for rounds 11, 12 and 13 ALL asked for a further 1 mm shift left, and all
three quoted the state before the round-11 move: letter 4.34 pt, content 1.61 to 2.07 mm.
None is applied, and the reason is the same every time. The panel's letter ink has been
measured at 0.68 mm since round 11; 1 mm left of here puts it at -0.32 mm, off the canvas,
and puts the content at 0.27 mm against its siblings' 1.10 and 1.44. That is a 1 mm
misalignment in the other direction, created to fix one that the renders say is 0.17 mm.

``sibling_left_ink`` reads the two siblings' PNGs at build time instead of quoting numbers
that go stale, which is how the stale ones were found, and the build prints all six
figures on every run so the next note can be written against them.

The person is named
--------------------
Rounds 1 to 12 left the user stencil unlabelled, on the argument that the glyph says it
and the word costs one of 25. The two stencils draw the SAME face: one circle, two dot
eyes, one straight mouth. What separates them is the hub's two antennae, which stand
0.59 mm above the head, and the user's torso bracket. The panel's one semantic boundary,
a person outside the harness and an agent inside it, was resting on 0.6 mm of hairline
plus the container's border, and the user was the panel's one unlabelled block.

The word goes ABOVE the stencil, because below it is where the return arrow comes up on
the stencil's own centre line, and it is lower case like the band's name and the card's
and unlike the four role names: the user is not a role inside the harness. The stencil
also prints at grey 118 against the hub's 35, which the build reports.

The antennae are not redrawn. They are the reused cartoon's own line work, and the review
asked for them at 1.2 mm clear of the head crown, which is an edit to the vector art
rather than to this file. The label is what carries the boundary here.

A stencil is placed by its ink, not by its box
-----------------------------------------------
``draw_user`` already corrects for this on the return arrow. ``draw_orchestrator`` did not,
and the hub's face paid for it twice: its ink stood 0.57 mm left of the "Orchestrator" it
sits over, and its ink bottom landed 1.2 mm above the line the three chip glyphs close on,
four times ``GLYPH_BOT_TOL``. The face is measured and placed on its own ink now, in both
directions, and the chips are drawn first so the hub has their baseline to stand on.

Its SIZE stays exempt. The hub's ink is 4.7 x 5.3 mm against the chips' 7.2 to 9.0 mm wide
by 7.2 mm tall, because a head, two eyes, a mouth and two antennae hold less line than a
cell with four bodies, and ``ORC_THIN`` shows the stencil's stroke is the heavier one at
0.63 pt against the family's 0.6. A baseline and a centre line are not size.

Every arrowhead lands on drawn ink
-----------------------------------
The return arrow into the user is the last mark in "one design report -> the person who
asked", which is half of what this panel says, and round 6 ended it on bare paper. The
user stencil is an open bracket whose imshow extent runs past its last ink, and the arrow
was aimed at the extent. ``draw_user`` now closes the torso at the stencil's own ink
bottom and returns that rule, and ``main`` measures the canvas for ink in the window above
the arrow's tip rather than trusting the arithmetic that put it there.
"""
from __future__ import annotations

import subprocess
import sys
from itertools import combinations
from pathlib import Path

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
import matplotlib.colors as mcolors
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

from agstyle import (AGENT, EMPH_CHAIN, FIG1_LABEL, NAME, STRUCT, TINY, apply, ax_at,
                     panel_letter, save_all, tint, width_in)

apply()
# The two reused cartoons are line art, and matplotlib resamples an imshow to the save
# resolution. At the house 300 dpi the orchestrator's antennae go soft, so this panel
# writes at 600, which is what a journal asks of line art. Nothing else changes.
matplotlib.rcParams["savefig.dpi"] = 600
GLYPH_DPI = 1800                        # source raster, kept above the 600 dpi placement
MEASURE_DPI = 600                       # the canvas the ink-area check is measured on

# --------------------------------------------------------------------------- paths
SCRATCH = Path("/hpc/scratch/group.data.science/yang-joon.kim/claude-tmp/claude-5223"
               "/-hpc-projects-data-science-yangjoon-kim-github-repos-manuscript-agentic-reg-seq-design"
               "/7ac180d9-313a-4d61-8ee9-46f3563db759/scratchpad/figwork")
GLYPHS = SCRATCH / "assets" / "extracted2"
CACHE = SCRATCH / "tmp" / "glyphcache"
OUT = Path(_MFIGS) / "figures"

# --------------------------------------------------------------------------- geometry
# Rows, top-down, in inches. The panel height is their sum; nothing here is eyeballed.
W = width_in("full")                    # 6.693 in
#: The two side margins are different numbers, because they answer different questions.
#: The RIGHT margin sets the container's right edge and already lands inside the siblings'
#: range (panel a 2.03 mm, panel b 1.36, panel c 2.12), so it does not move. The LEFT
#: margin has to put this panel's leftmost ink on the same line as the other two panels in
#: the stack, and at 0.085 in the user stencil's ink stood 2.07 mm in against their 1.44
#: and 1.36. See the module docstring.
M = 0.085                               # right margin
#: Left margin, 0.79 mm inside the right one. Solved on the rendered canvases rather than
#: chosen: at 0.085 in the user stencil's ink stood 2.07 mm in, at 0.0605 it stood 1.44 mm
#: in, and the two siblings' content ink now prints at 1.10 mm (panel b) and 1.44 mm
#: (panel c). This margin puts panel a's content on the MIDPOINT of that pair rather than
#: on one end of it. See the module docstring.
M_L = 0.0538
#: The panel letter's own left, in inches, as ``panel_fig1b.py:1631`` sets it. Its ink then
#: starts 0.68 mm in against panel b's own 0.76 mm, the difference being the side bearing
#: of an "a" against a "b".
LETTER_X = 0.020
#: Where the leftmost ink of the whole panel, and of its content below the letter, must
#: land. Measured off the siblings' rendered canvases, not chosen: letters at 0.76 mm
#: (panel b) and 0.17 mm (panel c), content at 1.44 mm in both.
EDGE_INK = (0.020, 0.035)               # the panel letter: 0.51 to 0.89 mm
CONTENT_INK = (0.0441, 0.0559)          # everything under it: 1.12 to 1.42 mm

# ------------------------------------------------- what the arrowheads cost in height
#: Two of the panel's vertical gaps exist only so that a lane can land an arrowhead on the
#: box it reaches, so the head's drawn length is an INPUT to the panel's height and has to
#: be set before the stack that spends it. The arguments for the numbers themselves are at
#: ``OPEN_HEAD_W`` and ``DISP_HEAD_W`` below.
ARROW_LW = 0.6
HEAD_SCALE = 4.2 * ARROW_LW / 0.5
OPEN_HEAD_W, OPEN_HEAD_L = 0.40, 0.52
DISP_HEAD_W = 0.24
OPEN_HEAD = f"->,head_length={OPEN_HEAD_L},head_width={OPEN_HEAD_W}"
DISP_HEAD = f"-|>,head_length=0.4,head_width={DISP_HEAD_W}"
#: Every arrow and every lane stops this far short of the thing it touches, at BOTH ends.
GAP_ARROW = 0.015
#: Drawn length of the panel's one open head, in inches. Every mark that drops out of a
#: lane onto a box carries it.
HEAD_LEN = OPEN_HEAD_L * HEAD_SCALE / 72.0
#: A head may be at most one HEAD_MAX_F-th of the arrow it sits on. Round 12's report drops
#: carried 2.37 mm of head on 2.20 mm of run and read as chevrons rather than arrows. Round
#: 15 held this for the report drops and NOT for the revise lanes' drops, which carry the
#: same head: at 2.21 mm of drop the re-run lane's head was 42% of its own arrow. One rule,
#: applied to every open head in the panel, and ``main`` measures all six drawn runs.
HEAD_MAX_F = 3.0

# ------------------------------------------------- the vertical stack
#: Drawn ink height of a 6 pt label in this font, ascender to descender: the harness's
#: name, the two lane labels and the report's name all carry a descender. FOUR of the
#: panel's vertical terms are derived from it, so ``main`` measures the rendered type
#: against it rather than trusting the number.
TYPE_H = 0.0833
#: Air between a 6 pt label's ink and the structural mark nearest it.
TYPE_CLEAR = 0.036
#: Where the panel letter's own box top stands, in inches down from the top of the canvas.
LETTER_Y = 0.0225
#: The container's TOP BORDER carries the harness's name, set into it the way a lane is set
#: into its own label, so the panel's top margin is half that type plus the air the panel
#: letter already stands off the canvas: the name's ink top then lands on the letter's.
#:
#: Rounds 10 to 15 gave the harness a strip of its OWN under the container -- a fill, then
#: two rules -- and the complaint each round was the same: 0.24 in of panel height for two
#: words. The container's border already says "inside the agent", and a name set into that
#: border is the same claim with no second compartment to pay for. See ``draw_frame``.
FRAME_TOP = TYPE_H / 2 + LETTER_Y
#: ...and the panel's bottom margin, which carries no type and is air.
M_BOT = 0.030
#: A container border to the nearest lane. What this gap holds is not free air: each lane's
#: label is set INTO the lane, so the gap is half that label plus ``TYPE_CLEAR``.
EDGE_GAP = TYPE_H / 2 + TYPE_CLEAR
#: A lane to the box it drops an arrowhead onto. DERIVED: the drop starts ``GAP_ARROW`` off
#: the box and the head may take a third of what is left, which is ``HEAD_MAX_F * HEAD_LEN``
#: of drawn arrow. Round 15 carried 0.102 here, chosen as "the larger of two floors plus a
#: little", and the re-run lane's head then ran 42% of its own 2.21 mm drop.
V_GAP = HEAD_MAX_F * HEAD_LEN + GAP_ARROW
#: The INBOUND revise lane: the comp biologist raises a blocking issue and the hub receives
#: it. It is one of TWO, which is what the spec asks for. Round 13 drew it alone, on the
#: argument that the dispatch comb reached all three roles and so the re-run was that comb
#: firing again. The comb is gone, and a loop drawn with one inbound lane and no outbound
#: one cannot say which roles re-fire: §4.4 names the AI/ML Research Scientist and the
#: Computational Biologist and never the Biologist. The outbound lane is ``RERUN_Y``.
LOOP_Y = FRAME_TOP + EDGE_GAP           # comp biologist raises the issue, hub receives it
#: The OUTBOUND revise lane, the second of the two the spec asks for. §4.4 re-delegates the
#: AI/ML Research Scientist and then the Computational Biologist, capped at two rounds, and
#: the Biologist is the one role it never re-runs. The lane leaves the hub's top edge and
#: lands on the AI/ML chip; the report file already in the row carries the re-run on to the
#: comp biologist.
#:
#: It stands where round 13's dispatch comb stood. That comb was one 95.7 mm spine off the
#: hub with three matched legs onto the three chips: the canonical one-to-many fan-out,
#: carrying 10.3x the weighted ink of the sequence it had to be read against. A reader
#: concluded the three sub-agents run at once, which the spec forbids at its line 36, and
#: because one mark reached all three roles the blocking-issue loop then said the Biologist
#: re-runs too. Breaking the spine for three numerals repaired neither reading.
#:
#: The hub now draws ONE dispatch, into the Biologist, in the row itself, and the order is
#: the row read left to right. See ``draw_row``.
#:
#: Its y is derived: it stands ``LOOP_SEP`` under the inbound lane, and the pair then
#: stands ``V_GAP`` over the row. See ``LANE_DROP_MIN`` for what pins that last gap.
#:
#: Floor on the gap between the two horizontal lanes that cross the panel. Round 7 ran two
#: lanes 1.87 mm apart in one colour at one weight for a 63 mm overlap, and at 170 mm print
#: they read as a single doubled rule. The two lanes share a grey, a weight and now a dash,
#: so what separates them is this gap, their two labels, and heads pointing opposite ways.
#:
#: 0.100 and not round 15's 0.160. An independent reviewer traced the OUTBOUND lane on its
#: own, off the hub and onto the AI/ML Scientist, and read a forward shortcut past the
#: Biologist. A lane read on its own is the failure; what denies it is the pair, because a
#: path that comes down into a box and leaves it again 2.4 mm along is a turn and not a
#: shortcut. At 4.06 mm apart the two lanes were far enough to be read one at a time.
LOOP_SEP = 0.100
#: ...and a CAP on the same gap, which is round 15's replacement for the rule that the
#: outbound lane must sit nearer the chip row than the inbound lane. That rule was written
#: when the outbound lane was solid and the two were different kinds of mark. They are one
#: circuit now -- comp biologist, back to the hub, out again -- so they have to read as a
#: PAIR, and a pair is what two lines inside 5.1 mm of each other make. Round 14 ran them
#: 5.97 mm apart with 2.54 mm from the lower one to the row, so the lanes grouped with the
#: row rather than with each other and took 11.1 mm of panel between them.
LOOP_SEP_MAX = 0.125
#: How far a lane's final leg must drop before its arrowhead, in inches. DERIVED from the
#: head it carries rather than chosen: the drop is an arrow like any other and the head may
#: take a third of it. Round 15 ran 0.085, which let the re-run lane's head cover 42% of its
#: own drop while the build asserted the same rule on the report drops.
LANE_DROP_MIN = HEAD_MAX_F * HEAD_LEN
RERUN_Y = LOOP_Y + LOOP_SEP
#: Both revise lanes. Round 14 dashed the inbound one and left the outbound one SOLID, on
#: the argument that an issue is reported and work is sent. A reviewer who did not know
#: that traced the solid lane off the hub, over the Biologist, onto the AI/ML Scientist and
#: read a forward shortcut that skips a role -- the parallel-dispatch misreading, drawn by
#: the mark that exists to deny it. The dash separates the LOOP from the flow now, which is
#: the distinction a reader has to make, and the two lanes are separated from each other by
#: height, label, length and head direction, which they already were.
LOOP_DASH = (2.0, 1.2)
#: matplotlib multiplies a dash sequence by the line's width (``lines.scale_dashes``), so a
#: dash asked for in points comes out at ``lw`` times its size. Round 8 asked for (2.0, 1.2)
#: pt on a 0.5 pt line and printed 0.34 mm on, 0.25 mm off: a 0.59 mm period against the
#: 1.13 mm the constant names. ``lane`` divides the sequence by the width it draws at, and
#: ``main`` measures the printed period off the canvas rather than trusting the arithmetic.
#: The rcParam is left alone because ``agstyle.apply`` is shared with six other panels.
LOOP_DASH_TOL = 0.15                    # of the intended period
#: The revise lanes are the one mechanism this panel adds beyond a straight chain, and at a
#: plain arrow's weight in a quiet grey they were the same mark as a hand-off. They are
#: drawn at this weight, with an open head no other mark uses, so a greyscale reader cannot
#: take the outbound lane for a second dispatch out of the hub.
#: 0.85 and not round 13's 0.9, which is this constant's own floor at 1.4x a plain
#: arrow's. The panel draws TWO lanes now, which is what §4.4 and the spec both ask for,
#: so the loop's total ink went up and every lever that does not cost a claim was taken.
LOOP_LW = 0.85
#: Open, and drawn at the panel's ONE arrowhead weight rather than at the lane's.
#:
#: The open head is the third channel that separates a revise lane from a plain arrow, and
#: it only exists if the white between a wing and the lane's own stroke survives the press.
#: That white measures ``(head_width x HEAD_SCALE - stroke)`` wide, so at the lane's own
#: 0.9 pt the head has to grow to stay open: round 12 shipped head_width 0.32 on a 0.9 pt
#: line, which is 2.03 mm of printed head against a dispatch head's 1.06 mm. The panel's
#: largest arrowhead then belonged to the exception, and it landed on the hub, which is the
#: box a reader starts from.
#:
#: The head is drawn at ``ARROW_LW`` instead, which is what every other head in the panel
#: draws at, so the same white survives on a head 1.42 mm wide. The lane keeps its 0.9 pt.
#: One weight for every arrowhead, and the lane's weight is then free to mark the exception
#: without the head doing it a second time.
#:
#: It is also the REPORT family's head, which it was not in round 12. Two head shapes is
#: what the panel has relations for: a filled head is work handed to a role, and an open
#: head is something written and read. A blocking issue going back to the orchestrator is
#: the second of those -- ``interpretation_report.has_blocking_issues`` is a field in a
#: file -- so it takes the open head, and the dash, the 0.9 pt weight and the 16-level ink
#: step are what mark it as the exception. A third head shape would have had to be read,
#: and at 0.35 mm of surviving white there was no room to draw one.
#:
#: 0.40 and not round 13's 0.34, and 0.52 of length and not 0.38. The white inside a "->"
#: head grows linearly from nothing at the tip to about ``head_width x HEAD_SCALE`` at the
#: base, so the WIDTH sets how open the head ever gets and the LENGTH sets how much of the
#: head holds it. Round 13 measured 0.42 mm at the widest -- over the 0.35 mm floor -- and
#: held that for 0.04 to 0.08 mm of a 0.47 mm head. A press that spreads ink by a tenth of
#: a millimetre closes a head that is open over a twelfth of its length, and the open head
#: then prints as the filled one the panel reserves for a dispatch: the two in-row report
#: files would read as the Biologist handing work to the AI/ML Scientist.
#:
#: Both numbers are capped by something. The width is capped by ``HEAD_RATIO_MAX`` against
#: the dispatch head, which grows with it (``DISP_HEAD_W``). The length is capped by the
#: report drop, because a head may not be more than a third of the arrow it sits on, and
#: that is why ``CARD_H`` grew with it.
#:
#: ``OPEN_HEAD_W``, ``OPEN_HEAD_L`` and the style string are set with the vertical stack at
#: the head of this section, because ``V_GAP`` is derived from the head's drawn length.
LOOP_HEAD = OPEN_HEAD
#: The dispatch head: filled, and the reference every other head in the panel is measured
#: against. It is matplotlib's own "-|>" at a wider setting than the 0.20 default, because
#: the open head had to grow to stay open and nothing that is not a dispatch may carry a
#: bigger mark than a dispatch does. A filled head has no white inside it to lose, so this
#: one is set by the ratio and by nothing else. It is set with the vertical stack above,
#: beside the open head it is measured against.
#: The widest printed white sliver inside an open head, in inches. 0.35 mm is the floor a
#: 300 dpi press and a PDF downsample both keep.
HEAD_SLIVER = 0.0138
#: One floor, because there is now one open head: the revise lane and the report family
#: draw the same glyph at the same weight. Round 12 carried a second floor at 0.25 mm,
#: written to let a smaller report head through, and a floor written to let a mark pass is
#: not a floor.
#: A lane's label used to float between the container's border and the lane, and position
#: was the only thing that said which of the two it belonged to. Each label is now set INTO
#: its own lane: the lane breaks for it, leaves this much air on each side of its ink, and
#: resumes. A label a line breaks for cannot belong to anything else.
LOOP_INSET_PAD = 0.045
#: Where the revise lane's label stands along its horizontal run, as a fraction from the
#: end the lane LEAVES.
#:
#: Round 10 straddled the label across the nearest gap between two chips, on the rule that
#: a label wholly inside one chip's column is read as that chip's word. Straddling is the
#: wrong half of that rule. "re-run, max 2 rounds" stood with 7.6 mm of its 19.0 mm over
#: the Biologist against 4.8 mm over the AI/ML Scientist, so a reader pairing the words
#: with the box under them read the Biologist as re-running. §4.4 re-runs the ML
#: coordinator and the comp biologist only, and the Biologist is the one role the spec
#: names as not re-run.
#:
#: What matters is not whether a label stands over a chip but WHICH chip. "blocking issue"
#: names the loop, and the loop touches the AI/ML Scientist and the comp biologist, so it
#: straddles the gap between those two and stands over the Biologist not at all. The caps
#: below are two-sided and ``main`` measures both off the drawn ink.
#:
#: Round 12 ran this lane at "blocking issue: re-run 2-3, max 2 rounds": 37.8 mm of type,
#: 7 of the panel's 21 drawn words, carrying three separate claims in one string. "Re-run
#: 2-3" reads first as "re-run two to three times", four words from "max 2 rounds" in the
#: same sentence, and its intended reading needs the reader to find the comb's numerals.
#: The lane says what fires the loop and the caption says what the loop then does.
#:
#: 0.165 is solved, not chosen: it puts the label's centre on the midpoint of the gap
#: between the AI/ML chip and the comp biologist's, which is the gap the loop spans.
#:
#: The OUTBOUND lane's 0.205 is solved the same way and against the same rule, on the one
#: stretch of its run that stands over no chip at all: the lane leaves the hub at
#: ``RESTART_X`` and the Biologist's chip starts 29.4 mm later, so the words fit between
#: the two with 4 mm of drawn lane on each side. What they stand over is the HUB, which is
#: the box §4.4 puts the re-delegation in, so the box under the label is the right answer
#: to "whose word is this". ``RESTART_X`` was moved left to open that stretch.
LOOP_LAB_F = dict(back=0.165, fwd=0.205)
#: Each lane's label, and nothing else. See above. The inbound lane says what FIRES the
#: loop; the outbound one says what the hub then does and how often, which is the scope and
#: the cap the panel drew nowhere in round 13.
#:
#: The forward lane names its TARGET, and an independent review is why. Both lanes are
#: dashed, both run above the chain, and they travel in opposite directions. Two reviews in
#: a row read the forward lane as a shortcut from the Orchestrator that SKIPS the Biologist,
#: and the second said it "contradicts the intent". It does not: the Orchestrator really
#: does re-run the AI/ML Scientist alone after a blocking issue, and the Biologist really is
#: not re-run. The arrow was right and unreadable.
#:
#: Dashing it was not enough, because a dash separates it from the SOLID chain, not from the
#: other dashed lane beside it. Naming the target does separate them: a reader who sees
#: "re-run AI/ML" need not trace the line to learn where it lands, and the word confirms the
#: arrowhead rather than leaving it to be inferred. It costs one word of the panel's 25.
LOOP_LAB = dict(back="blocking issue", fwd="re-run AI/ML, max 2")
#: How much of a lane label may stand over a chip its own lane or loop touches. That chip's
#: name is the right answer to "whose word is this", so the label may sit on it.
LAB_OVER_MAX = 0.60
#: ...and how much may stand over any other chip, which is the misreading above. A later
#: round cannot walk the label back without this one firing: round 10's measured 0.40 over
#: the Biologist passed LAB_OVER_MAX and was the panel's worst defect.
LAB_FOREIGN_MAX = 0.10
#: Which chips each revise lane touches, by index into ``BOX_X``: §4.4 re-delegates the ML
#: coordinator and the comp biologist. The Biologist is index 0 and is foreign to both.
LANE_CHIPS = dict(back=(1, 2), fwd=(1, 2))
#: How much drawn lane must survive on EACH side of a label's break, in inches. A label
#: that eats its own lane up to the corner leaves nothing to tie the words to the arrow.
LANE_RUN_MIN = 0.080
ROW_TOP = RERUN_Y + V_GAP               # the orchestrator and the three sub-agent chips
#: One stroke weight for every chip glyph, and the drawn size of each. These sit here
#: rather than with the glyph functions because ``ROW_H`` is derived from them.
GLYPH_LW = 0.6
GLYPH_S = {"biologist": 0.300, "aiml": 0.320, "comp": 0.300}
#: Air between a chip's border and the ink inside it, in inches, the same on all four
#: sides. 1.02 mm around a 7.2 mm glyph in a 9.3 mm box.
#:
#: 0.040 and not round 15's 0.050. ``ROW_H`` is the chip's glyph plus this twice and
#: nothing else, so the padding is the only part of the row a Tufte complaint can reach:
#: the glyph family's 7.22 mm of ink is pinned by ``MOTIF_STUB_MM``, which is a floor in
#: millimetres on the bare sequence showing past the outermost hit, and shrinking the three
#: glyphs to buy height fires it. That is what stops the row going below 9.3 mm.
CHIP_PAD = 0.040
#: Half the drawn ink height of a chip glyph, DERIVED from the family's tallest. The cell's
#: body is a circle of radius ``0.46 * s`` and the other two close on it: the network's
#: ``(0.34 + NET_R) * s`` and the motif's two stacked rows both come out 0.002 in under it.
#: Half a stroke is added because a stroke straddles the path it is drawn on.
GLYPH_INK_HALF = 0.46 * GLYPH_S["biologist"] + GLYPH_LW / 144
#: A chip is as deep as its glyph plus its padding, and that is the whole of it. Round 14
#: stacked the name UNDER the glyph and paid for the glyph's height, the name's height and
#: the air between: 15.24 mm for one icon and one word. They stand side by side on the
#: chip's centre line now, so the name costs width, which the row has, instead of depth,
#: which it does not. 9.8 mm against 15.2.
ROW_H = 2 * (CHIP_PAD + GLYPH_INK_HALF)
ROW_BOT = ROW_TOP + ROW_H
#: The return lane: the three role reports drop onto it, it carries them back INTO the
#: orchestrator, and the one assembled report leaves the orchestrator on it for the user.
#:
#: NO CARD. Rounds 6 to 15 drew "one design report" inside a box of its own hanging off the
#: hub's bottom edge, 0.252 in deep -- a quarter of the panel's height for three words and
#: a border. The depth was pinned by the report drop's arrowhead, which needs ``V_GAP`` and
#: not a box, and what the box itself claimed was that the hub assembles the report. The
#: lane claims it instead, and more exactly: every role's report rises INTO the hub and one
#: report comes back out of it, which is what ``_assemble_master_report()`` does. The words
#: are set into that outgoing lane, standing under the hub where the card stood.
RET_Y = ROW_BOT + V_GAP
FRAME_BOT = RET_Y + EDGE_GAP
H = FRAME_BOT + M_BOT
ROW_MID = ROW_TOP + ROW_H / 2
#: The glyph and the name share the chip's centre line; neither has a line of its own.
GLYPH_CY = LABEL_Y = ROW_MID
#: The glyph stands in a fixed column at the chip's left padding, so all four icons line up
#: across the row, and the name is CENTRED in what is left. Round 15 drew both the
#: alternatives: left-packing the name too leaves 13 mm of empty box after "Biologist",
#: and centring the glyph-plus-name group as one block puts the four icons at 2.0, 2.8,
#: 6.7 and 5.4 mm from their own borders, which prints as a wavy line of icons.
#:
#: The column is the family's widest glyph plus a hair: the motif's sequence rule measures
#: 2 x ``MOTIF_W`` x ``GLYPH_S["comp"]`` plus a stroke, 9.05 mm, and ``main`` asserts the
#: three measured ink widths fit.
GLYPH_COL_W = 0.360
#: Air between the glyph column and the name beside it.
GLYPH_LAB_GAP = 0.058
#: How much room the widest name must have left over inside its own half of the chip, on
#: EACH side, in inches. Under this the name reads as filling the box rather than sitting
#: in it, and ``BOX_W`` is what has to move.
LAB_SLACK_MIN = 0.020
#: Drawn width of the reused orchestrator face: the imshow BOX, not the face's ink, which
#: fills 4.7 x 5.3 mm of a 6.9 mm square box. An earlier comment here claimed the number
#: was solved so the ink stood as tall as the tallest chip glyph; it never did, and the
#: paragraph below is the argument that it does not have to.
ORC_FACE = 0.330
#: Round 5 measured the hub's face as the lightest mark in the row, at 4.28 mm2 against the
#: chips' 8.6 to 10.3, and asked whether it should be equalised with them. It cannot be
#: equalised: a head, two eyes, a mouth and two antennae hold less line than a cell plus
#: four bodies or an eight-edge network, and matching the chips' ink at the family's stroke
#: weight needs 1.87x the line length, which is a face 0.51 in wide in a 0.60 in row.
#:
#: It can be CLOSED ON, and round 13 did not. At 0.272 in the hub carried 43% of a chip
#: glyph's ink inside a box of the same width, so the left third of a 170 mm row read as
#: empty. The face is drawn at 0.330 in instead: the same stencil, 21% wider, with its
#: half-height still under the three chip glyphs' so the row's air is unchanged and the
#: chips keep the size rank. The erosion goes up one step with it, because the stencil's
#: stroke scales with its drawn width and ``main`` holds every stencil to the row's 0.6 pt.
#:
#: The face is placed on the row's CENTRE line now rather than on a shared glyph baseline.
#: With the name standing beside the glyph there is no baseline for the four to close on,
#: and bottom-aligning a face 0.9 mm shorter than the chips' glyphs would hang it low
#: against the word next to it. ``main`` asserts the ink centres instead.
ORC_THIN = 2

# Columns. The user stands outside the container; everything the harness governs is inside.
USR_X, USR_W = M_L, 0.280
#: No USR_CX here. The stencil's box centre is not its ink centre, and aiming the return
#: arrow at the box is what put round 6's arrowhead on bare paper. ``draw_user`` measures
#: the ink and returns the only centre line this panel may use.
USR_THIN = 3                            # erosion that brings this crop to the row's stroke
#: Air between the user's label and the stencil's own ink, in inches. ``main`` measures it
#: off the drawn ink box rather than off the arithmetic that placed the word.
USER_LAB_GAP = 0.045
FRAME_X = 0.720
FRAME_W = W - M - FRAME_X
PAD = 0.130                             # container padding
#: One handoff gap, the same everywhere. 0.215 and not round 14's 0.260: the chips grew by
#: 0.9 mm each when the name moved beside the glyph, and the gap is what paid for it. Its
#: own floor is ``CARD_CLEAR``, because the report card ends one gap short of the first
#: chip and may not line up with it.
GAP = 0.215
#: Four boxes on one row at one gap, so the hub is EXACTLY a chip's width and the report
#: card under it takes the hub's. Round 10 carried a comment here saying the hub was the
#: wider one, "because the report card below it is the same width, and the card has to
#: hold a glyph plus three words on one line". Both halves had gone stale: ORC_W was a
#: literal 1.200 in against a derived BOX_W of 1.216, so the hub was 0.41 mm NARROWER than
#: each chip, and the card's glyph was deleted in round 7 (see the note above ``keyed``),
#: so the card now holds three words and nothing else. The hub's width is derived from the
#: row instead of written down, and the relation is asserted, so the claim and the number
#: cannot drift apart again.
BOX_W = (FRAME_W - 2 * PAD - 3 * GAP) / 4
ORC_X, ORC_W = FRAME_X + PAD, BOX_W
ORC_CX = ORC_X + ORC_W / 2
BOX_X = [ORC_X + ORC_W + GAP + i * (BOX_W + GAP) for i in range(3)]
BOX_CX = [x + BOX_W / 2 for x in BOX_X]
CHIP_PITCH = BOX_W + GAP
assert ORC_W == BOX_W, f"the hub is {25.4 * (ORC_W - BOX_W):+.2f} mm off a chip's width"
assert abs(BOX_X[2] + BOX_W - (FRAME_X + FRAME_W - PAD)) < 1e-6

#: Where the INBOUND revise lane comes down onto the orchestrator, and where the OUTBOUND
#: one leaves it. The outbound lane's foot stands to the RIGHT of the inbound lane's, so
#: the inbound lane's whole vertical leg stands clear of the outbound lane's horizontal run
#: and the two never cross. Nothing in this panel crosses anything.
#:
#: Both moved left in round 14, from 0.55 and 0.701. The two human gates no longer stand on
#: the hub's top edge -- they moved onto the line the user and the hub talk on, which is the
#: one mark in the panel that touches a person -- so the whole edge is free. The outbound
#: lane needs that room: its label is "re-run, max 2 rounds", 18.8 mm of type, and the only
#: stretch of its run that stands over no chip is the one between where it leaves the hub
#: and where the Biologist's chip begins. At 0.701 that stretch was 15.8 mm and the words
#: did not fit in it; at 0.26 it is 29.4 mm and they fit with 4 mm of drawn lane on each
#: side. Round 10 put 40% of this same label over the Biologist, the one role §4.4 never
#: re-runs, and that was the panel's worst defect that round.
#:
#: Round 15 pulled them together. 4.3 mm apart on a 31.6 mm edge, the two feet read as two
#: separate things touching the hub; at ``HAIRPIN`` they read as one path doubling back on
#: it, which is what the loop is. That is the second repair to the misreading the dash
#: fixes: a line that visibly turns around cannot be a shortcut forward.
REDELEG_X = ORC_X + ORC_W * 0.100
RESTART_X = ORC_X + ORC_W * 0.175
#: How far apart the two feet may stand on the hub's top edge, in inches. Under the floor
#: the two dashed risers print as one doubled line; over the cap they stop reading as one
#: turn and go back to being two marks that happen to touch the same box.
HAIRPIN = (0.060, 0.120)
#: Radius of the filled dot on the hub's top edge where the OUTBOUND revise lane leaves it.
#:
#: An independent reviewer traced that lane off the hub, over the Biologist and onto the
#: AI/ML Scientist and read a forward shortcut skipping a role. Three channels already said
#: otherwise -- the dash, the open head, the word "re-run" -- and all three say what KIND of
#: mark it is; none of them says which END it starts from. A line with a dot at one end and
#: an arrowhead at the other has one reading, and the dot stands on the hub, which is the
#: box §4.4 puts the re-delegation in. Nothing else in the panel carries a tail mark, so the
#: dot also pairs the lane with the arrowhead landing HAIRPIN to its left: one path, into
#: the hub and out again.
#:
#: 0.010 in is 0.51 mm, under half the 1.42 mm open head it is read against, so the tail
#: cannot outweigh the direction mark at the other end. ``main`` asserts the ratio.
LOOP_FOOT_R = 0.010
#: Where the outbound lane lands on the AI/ML chip's top edge, as a fraction of the chip's
#: width from its left edge.
DISP_F = 0.16
#: Where the row's three numerals stand, above the arrow that enters each chip.
#:
#: Round 13 set them in the breaks of a dispatch comb, 1.44 to 1.82 mm from the spine
#: segment on their LEFT and 2.65 to 3.01 mm from the leg they numbered, so each numeral
#: bound backwards to the run before it. Each numeral now stands directly over the arrow it
#: numbers, which is the arrow that starts that step: 1 over the hub's dispatch into the
#: Biologist, 2 over the file the Biologist writes and the AI/ML Scientist reads, 3 over the
#: file the AI/ML Scientist writes and the comp biologist reads. §4.1 issues Task calls 2, 3
#: and 4 in that order and §4.3 passes each report through disk, so one numbered mark enters
#: each chip and the row is read left to right.
NUM_UP = 0.105                          # how far over the row's arrows a numeral stands
#: Air between a numeral's ink and the arrowhead under it, in inches. ``main`` measures it.
NUM_CLEAR = 0.030
#: Where the clarify balloon's tail points: ON the dialogue line, between the user's own
#: ink and the container's border.
#:
#: A balloon's tail points at who is speaking. Rounds 6 to 13 stood both balloons on the
#: HUB's top edge with their tails landing on the hub's border, so the picture said the
#: Orchestrator asks and the Orchestrator ticks. ``confirm_design_plan`` is a human
#: approval, and the panel drew the agent approving itself. Round 13's code comment claimed
#: the balloons stood "directly over" the user-to-hub line; measured on the render, that
#: line ran x 8.26 to 21.30 mm and the balloons stood 1.14 and 7.59 mm past its right end
#: and 7.5 to 12.2 mm above it, overlapping it nowhere.
#:
#: Both tails now land on the line itself. It is the one mark in the panel that touches a
#: person, so a gate standing on it is a gate a human answers, and the balloons stand
#: OUTSIDE the container's border, on the user's side of the thing the harness governs.
#:
#: The pair has 9.8 mm to live in: the user's ink ends at 8.5 mm and the container's border
#: stands at 18.3 mm, and a balloon straddling that border would break the mark that puts
#: the person outside the harness. ``GATE_S`` is solved against that span.
ASK_X = 0.406
#: §6 names TWO human-in-the-loop gates and rounds 1 to 11 drew one. ``clarify_at_start``
#: asks four questions before anything runs; ``confirm_design_plan`` (default True) puts a
#: filled plan table in front of the user, Proceed or Modify, before any HIGH-risk
#: optimization, which is the AI/ML Scientist's. With one balloon the panel said the user
#: speaks once and then only receives a report, which is an autonomous run after the first
#: question and is not what the code does.
#:
#: The second gate is the same balloon with a tick in it instead of a question mark, and it
#: stands BESIDE the first one on the dialogue line, in the order §6 fires them. The caption
#: carries the timing: the tick fires before the HIGH-risk optimization.
GATE_X2 = ASK_X + 0.195
#: One size for both balloons. 0.150 and not round 13's 0.165: two balloons plus the air
#: between them have to fit between the user's ink and the container's border, which is
#: 0.386 in of page, and at 0.165 the pair reaches across the border.
GATE_S = 0.150
#: How far apart the two balloons must stand, in inches, measured edge to edge.
GATE_SEP = 0.045
#: How far a balloon's roof must stand off the mark above it, in inches.
GATE_CLEAR = 0.050
#: Half the white gap punched in the container's border where a lane crosses it. The left
#: border is what puts the user outside the harness, so a crossing must not read as a join.
BORDER_BREAK = 0.030

#: Where the return lane rises INTO the hub's bottom edge, and where the one assembled
#: report leaves it, as fractions of the hub's width from its left edge.
#:
#: §4.4: ``_assemble_master_report()`` reads the three role JSONs and the orchestrator adds
#: the summary, and §4.1 Step 5 puts the assembly inside the orchestrator. So every report
#: goes IN at one foot and one report comes OUT at the other, with 6.3 mm of bare lane
#: between the two feet: the lane visibly stops at the hub and a second lane starts there.
#: Round 15 drew a boxed card instead and ran the collector lane into its right edge, which
#: said the three roles pool into a document rather than into the role that writes it.
#:
#: They stand far apart, unlike the revise loop's two feet, and that is the point: the loop
#: TURNS AROUND on the hub's top edge and this does not. 0.70 is also what opens the
#: stretch of outgoing lane the report's name is set into, between the hub's foot and the
#: container's left border.
RET_IN_F, RET_OUT_F = 0.90, 0.70
RET_IN_X = ORC_X + RET_IN_F * ORC_W
RET_OUT_X = ORC_X + RET_OUT_F * ORC_W
#: Where "one design report" stands along the outgoing lane, as a fraction from the hub.
#: Solved, not chosen: it centres the words on the stretch between the container's left
#: border and the hub's own foot, so the name stands under the hub that assembles it and
#: no part of it straddles the border. ``main`` measures both.
REPORT_LAB_F = 0.355

NAME_PT, LEAD_PT, BAND_PT = 7.0, 6.0, 6.0
#: The hub's border. It stays at 0.65 pt because it is drawn in the panel's text ink, and
#: the quantity a reader weighs is how far the ink stands off the page TIMES how wide the
#: line draws: at grey 35 a 0.65 pt border already runs 143 on that measure.
LW_EDGE = 0.65
#: The three chip borders. They are the one colour channel the key rides on — the fills are
#: equalised on purpose and collapse to 4.9 sRGB units for a deuteranope — and at 0.65 pt
#: that key stood on 0.23 mm of line. 0.9 pt is 0.32 mm, and it also squares the row: at
#: grey 139 a 0.9 pt chip edge runs 104 against the hub's 143, where 0.65 pt ran 75 and the
#: hub's border was nearly twice the weight of the three boxes beside it.
CHIP_EDGE_LW = 0.9
#: How far the hub's border may outweigh a chip's on that measure.
EDGE_WEIGHT_MAX = 1.6
#: Drawn weight of every mark that carries the chain itself: the three handoff arrows, the
#: three report drops and the return lane. Round 10 drew them at 0.5 pt in ``STRUCT["arrow"]``
#: while the two revise lanes ran at 0.9 pt in the panel's text ink, so per unit of length
#: the exception to the chain printed about five times the weight of the chain, over about
#: 155 mm of run. The sequence of three is what the panel exists to show, so the chain is
#: lifted toward the loop rather than the loop lightened to nothing: see ``CHAIN_INK``. It
#: is set with the vertical stack above, because ``HEAD_SCALE`` is derived from it and the
#: panel's height is derived from that.
#: The report family: the two chip-to-chip report FILES of §4.3, the three drops onto the
#: return lane, the lane itself and the leg into the user. Round 11 drew all of those with
#: the same glyph the hub's delegation used — 0.6 pt, grey 110, a 1.02 mm filled head — so
#: one mark carried a delegation, a hand-off and a file write and a reader could not tell
#: which. The report path takes the report card's own faint ink and an OPEN head, and the
#: dark filled head is left to mean one thing: work is dispatched.
REPORT_LW = 0.6
#: ONE mutation scale for every arrowhead in the panel, which is the one ``arrow`` already
#: derives from ``ARROW_LW``. Round 12 ran the report heads at 6.4 against the dispatch's
#: 5.04 and gave them head_width 0.48, so each drop carried 2.37 mm of head on 2.20 mm of
#: run: the head was wider than the arrow was long, it read as a chevron rather than an
#: arrow, and the glyph meaning "a file was written" printed 2.2x the glyph meaning "work
#: was dispatched". One scale, and each family differs by head WIDTH alone. It is set with
#: the vertical stack above, for the same reason ``ARROW_LW`` is.
REPORT_HEAD = OPEN_HEAD                 # one open head, shared with the revise lane
REPORT_SCALE = HEAD_SCALE
#: How far the heaviest arrowhead in the panel may outweigh the dispatch head it is read
#: against, by printed outer width. The dispatch head is the reference because the panel's
#: key says the filled head means work handed to a role; nothing that is not a dispatch may
#: carry a bigger mark than a dispatch does.
HEAD_RATIO_MAX = 1.6
#: ``GLYPH_LW`` and ``GLYPH_S`` are set with the geometry, because ``ROW_H`` is derived
#: from them.
GLYPH_CONTRAST = 4.6                    # chip glyph ink against the chip fill it sits on
#: Every piece of type in the panel is 6 or 7 pt, which is small type, and small type is
#: held to 4.5:1 on the ground it sits on. Round 16 drew the report's name in the report
#: family's own grey, 145, which is 3.15:1: the faintest words in the panel, on the mark
#: that carries half of what the panel says. A label may take its lane's ink only where
#: that ink clears this; otherwise it takes the panel's text ink and the lane keeps its
#: family grey. ``main`` measures every drawn label against it.
TYPE_CONTRAST = 4.5
#: One contrast standard for every line that carries structure. Round 5 drew the
#: container's border in ``STRUCT["edge"]``, which stands 1.4:1 off page white, in the same
#: file that deleted the band's hairline separators for being unresolvable at that exact
#: contrast. The border is load-bearing, because its left side is what puts the user
#: outside the harness, so it takes the darker grey and the build asserts the floor.
STRUCT_CONTRAST = 2.0
#: The container's border draws thinner than any flow mark in the panel. Round 12 gave the
#: border, the band's top rule, the two in-row report arrows, the three drops, the return
#: lane and the leg into the user ONE grey at one weight, so the mark that puts the user
#: outside the harness could not be told from a flow arrow by ink. The border is a FRAME;
#: it is solved one step lighter and drawn narrower, below, and the flow keeps the weight.
FRAME_LW = 0.40
#: The container's corner radius. 0.030 and not round 15's 0.050, because the top border
#: now BREAKS for the harness's name and the break has to start where the corner arc stops
#: being an arc: a shorter arc leaves the name its air without the break eating a corner.
FRAME_R = 0.030
#: Air on each side of the harness name where the container's top border breaks for it.
BAND_PAD = 0.040
#: ...and the floor on the air between the border's cut end and the name's own ink, which
#: ``main`` measures. Under this the name reads as hung off the corner.
BAND_AIR_MIN = 0.025

#: The three roles are peers in one chain, so no chip may outrank the other two, and this
#: is the quantity that decides it. Two earlier rounds both tried to settle the fills by
#: printed grey and both failed. 198 / 168 / 228 put the darkest tone on the MIDDLE chip,
#: 60 levels below the lightest, and the blue block became the first thing the eye landed
#: on. Ramping them 205 / 213 / 223 fixed the luminance and left the weight wrong, because
#: equal luminance is not equal weight: the three hues sit at chroma 0.62, 0.70 and 0.33,
#: so matching their greys left the green at 0.24 chroma against the pink's 0.08 and simply
#: moved the rank from the blue chip to the green one.
#: Matching chroma alone then swings the other way: at chroma 0.155 the three chips print
#: at 222 / 220 / 202 and the pink is 20 levels down. Neither number is the thing a reader
#: weighs. What a reader weighs is how far the chip stands off the page, so that is what
#: this target is: CIELAB distance from white, which carries lightness and chroma in one
#: number. One target, solved per hue. See the module docstring for where the key lives.
WEIGHT = 20.0
#: The three fills carry NO rank, so they must also carry no tone step a reader could
#: mistake for one.
TONE_RANK_MAX = 8
#: ...and the FILLS are held tighter than that, to the figure the sibling panel already
#: holds: ``panel_fig1c.py:617`` keeps its four role chips inside 3 printed levels. Round
#: 12 ran 7.7 levels here, which passed ``TONE_RANK_MAX`` and still put the Biologist's
#: chip visibly lightest in a greyscale run. ``fill_for`` makes 3 reachable.
FILL_RANK_MAX = 3
#: How far two chip EDGES must stand apart for a deuteranope, in 8-bit sRGB. The edge and
#: the glyph shape are the two channels this panel's key rides on; the fills are not one of
#: them and do not survive the simulation.
DEUT_MIN = 25.0

#: One line per chip, so the four labels in the row share one baseline.
#:
#: ROUND 23 READS THE SHARED DICT INSTEAD OF EDITING A STRING. This line used to be
#: ``dict(NAME, aiml=NAME["aiml"].replace(" Research", ""))``, which shortened the name
#: locally -- the one thing ``agstyle.FIG1_LABEL``'s own comment says no panel may do.
#: It also carried a premise that has expired: "the caption carries the full name" was
#: true until ``manuscript#12`` merged, and the caption now says "AI/ML Scientist" too.
LABEL = FIG1_LABEL

# ------------------------------------------------- the harness band
#: Where the band's name starts. Round 11 put it at the container's padding, which is also
#: the orchestrator's left edge, and the two then shared a column edge to 0.1 mm: a reader
#: scanning that column read Orchestrator, then one design report, then knowledge harness,
#: as though the band's name were the hub's third line. The name stops at the container's
#: own border inset instead, 2.3 mm left of the hub, so the alignment is broken.
BAND_X = FRAME_X + 0.055
#: ``main`` measures the printed ink against ``BAND_X`` to this tolerance, in inches.
BAND_X_TOL = 0.015
#: How far left of the hub's edge the band's name must start. It cannot go much further
#: left: at FRAME_X + 0.040 the type stood 0.96 mm off the container's own border and read
#: as crowding it, so the name sits between the two.
BAND_OFF_HUB = 0.068

#: A pixel counts as ink when it prints this many greyscale levels under its own ground.
INK_DROP = 18
#: The three chip glyphs are a family, so they must agree in drawn size and in printed ink.
#: Round 7 held the half-height and the ink area and shipped a motif 85% wider than the
#: cell beside it, sitting 0.9 mm off the other two glyphs' baseline: a drawn bar track is
#: wide and light, so neither quantity could see its footprint. The family is now held to
#: its measured ink BOX as well, in width and in where its bottom falls.
GLYPH_HALF_TOL = 0.015
GLYPH_AREA_TOL = 0.15
GLYPH_W_TOL = 0.20                      # of the three glyphs' mean ink width
GLYPH_BOT_TOL = 0.012                   # one baseline for three glyph bottoms, in inches
#: How far a glyph's measured ink centre may stand off the centre line of the box and of
#: the word under it, in inches. 0.25 mm: half the stroke the family draws at.
GLYPH_CX_TOL = 0.010

#: Every word drawn inside the panel. The spec caps panel a at 25.
WORDS: list[str] = []
#: Every point size drawn inside the panel. The spec floors it at TINY.
SIZES: list[float] = []
#: Every string drawn inside the panel and the ink it is drawn in, for ``TYPE_CONTRAST``.
INKS: list[tuple] = []
#: Ink half-height of every glyph placed on ``GLYPH_CY``, for the row-balance assert.
GLYPH_HALF: dict[str, float] = {}
#: Which shape each chip carries. This is the panel's greyscale key.
GLYPH_SHAPE = {"biologist": "cell", "aiml": "network", "comp": "motif"}
#: Drawn stroke weight of each reused stencil, in points, measured off the stencil itself.
STROKE_PT: dict[str, float] = {}
#: How far a reused stencil's stroke may stand off the weight the drawn glyphs use.
STROKE_TOL = 0.12


def say(ax, x, y, s, **kw):
    """Draw a string and record it against the panel's word, type and contrast budgets."""
    WORDS.extend(s.split())
    SIZES.append(kw.get("fontsize", NAME_PT))
    INKS.append((s, kw.get("color", STRUCT["text"])))
    kw.setdefault("ha", "center")
    kw.setdefault("va", "center")
    kw.setdefault("fontsize", NAME_PT)
    kw.setdefault("color", STRUCT["text"])
    kw.setdefault("zorder", 6)
    return ax.text(x, y, s, **kw)


def ink_box(fig, t):
    """Drawn box of text artist *t*, in panel inches: (x0, y_top, x1, y_bot).

    The panel's single axes maps one data unit to one inch and its y axis runs downward,
    so a display extent divided by the figure dpi converts straight back into the panel's
    own coordinates.
    """
    b = t.get_window_extent(renderer=fig.canvas.get_renderer())
    return (b.x0 / fig.dpi, H - b.y1 / fig.dpi, b.x1 / fig.dpi, H - b.y0 / fig.dpi)


def ink_w(fig, t) -> float:
    """Drawn width of text artist *t*, in inches."""
    x0, _, x1, _ = ink_box(fig, t)
    return x1 - x0


def _linear(colour) -> np.ndarray:
    c = np.array(mcolors.to_rgb(colour))
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lum(colour) -> float:
    """Relative luminance, WCAG definition."""
    return float(_linear(colour) @ np.array([0.2126, 0.7152, 0.0722]))


def contrast(a, b) -> float:
    """Contrast ratio between two colours, 1.0 to 21.0."""
    x, y = sorted((lum(a), lum(b)))
    return (y + 0.05) / (x + 0.05)


def _encode(y):
    """Linear luminance to an 8-bit sRGB grey, scalar or array."""
    e = np.where(y > 0.0031308, 1.055 * np.abs(y) ** (1 / 2.4) - 0.055, 12.92 * y)
    return 255 * e


def grey8(colour) -> int:
    """The 8-bit grey *colour* prints as: Rec.709 luminance over linearised sRGB."""
    return int(round(float(_encode(lum(colour)))))


def grey8_img(img: np.ndarray) -> np.ndarray:
    """Per-pixel printed grey of an RGB float image, the same conversion as ``grey8``."""
    c = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
    return _encode(c @ np.array([0.2126, 0.7152, 0.0722]))


#: Viénot, Brettel and Mollon (1999): the linear deuteranope simulation, through LMS.
_LMS = np.array([[17.8824, 43.5161, 4.11935],
                 [3.45565, 27.1554, 3.86714],
                 [0.0299566, 0.184309, 1.46709]])
_DEUT = np.array([[1.0, 0.0, 0.0], [0.494207, 0.0, 1.24827], [0.0, 0.0, 1.0]])


def deuter(colour) -> np.ndarray:
    """*colour* as a deuteranope sees it, in sRGB 0 to 1."""
    v = np.clip(np.linalg.solve(_LMS, _DEUT @ (_LMS @ _linear(colour))), 0.0, 1.0)
    return np.clip(np.where(v > 0.0031308, 1.055 * v ** (1 / 2.4) - 0.055, 12.92 * v),
                   0.0, 1.0)


def apart(a, b, sim: bool = False) -> float:
    """Distance between two colours in 8-bit sRGB, as a deuteranope sees them or not."""
    f = deuter if sim else (lambda c: np.array(mcolors.to_rgb(c)))
    return float(255 * np.linalg.norm(f(a) - f(b)))


def chroma(colour) -> float:
    """How far *colour* stands off the grey axis: max channel minus min channel."""
    r, g, b = mcolors.to_rgb(colour)
    return max(r, g, b) - min(r, g, b)


#: sRGB primaries to CIE XYZ under D65, and the D65 white point.
_M_XYZ = np.array([[0.4124, 0.3576, 0.1805],
                   [0.2126, 0.7152, 0.0722],
                   [0.0193, 0.1192, 0.9505]])
_D65 = np.array([0.95047, 1.0, 1.08883])


def lab(colour) -> np.ndarray:
    """CIELAB coordinates of *colour*."""
    t = (_M_XYZ @ _linear(colour)) / _D65
    f = np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def weight(colour) -> float:
    """How far *colour* stands off the page, in CIELAB."""
    return float(np.linalg.norm(lab(colour) - np.array([100.0, 0.0, 0.0])))


def grey_exact(colour) -> float:
    """The printed grey of *colour*, unrounded, so a solver can bisect on it."""
    return float(_encode(lum(colour)))


def at_grey(colour, target: float):
    """The cut of *colour* that prints at greyscale *target*, keeping its hue.

    Lighter than the target, the colour is deepened toward the panel's text ink; darker, it
    is tinted toward white. This is what ``tint_for_weight`` does for the chip fills, on the
    quantity the fills are held to; the chip EDGES are held to printed grey instead, because
    a 0.18 mm line is read as a tone and not as an area standing off the page.
    """
    g = grey_exact(colour)
    if abs(g - target) < 1e-9:
        return mcolors.to_rgb(colour)
    op, down = (deepen, True) if g > target else (tint, False)
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        gm = grey_exact(op(colour, mid))
        if (gm > target) if down else (gm < target):
            lo = mid
        else:
            hi = mid
    return op(colour, (lo + hi) / 2)


def tint_for_weight(colour, target: float) -> float:
    """The tint amount that brings *colour* to CIELAB distance *target* from white."""
    assert weight(colour) > target, f"{colour} already stands closer to white than {target}"
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if weight(tint(colour, mid)) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def deepen(colour, t: float):
    """Mix *colour* toward the panel's text ink, keeping its hue."""
    a, b = np.array(mcolors.to_rgb(colour)), np.array(mcolors.to_rgb(STRUCT["text"]))
    return tuple(a + (b - a) * float(t))


def ink_for(colour, ground, ratio: float = GLYPH_CONTRAST):
    """The lightest cut of *colour* that still clears *ratio* against *ground*."""
    for t in np.arange(0.0, 1.0001, 0.01):
        c = deepen(colour, t)
        if contrast(c, ground) >= ratio:
            return c
    return deepen(colour, 1.0)


def mute(colour, s: float):
    """Mix *colour* toward the neutral grey that prints at its own luminance.

    Chroma falls and the printed grey barely moves, which is the second knob a chip fill
    needs: ``tint_for_weight`` can hold CIELAB distance off the page or printed grey, but
    not both, because at one distance the two trade against each other.
    """
    c = np.array(mcolors.to_rgb(colour))
    n = np.full(3, float(np.clip(grey_exact(colour) / 255.0, 0.0, 1.0)))
    return tuple(c + (n - c) * float(s))


def fill_for(colour, wt_target: float, grey_target: float):
    """A chip fill at one CIELAB distance off the page AND one printed grey.

    Round 12 solved the three fills on distance alone and they printed 220 / 213 / 214: a
    7.7-level spread against a cap of 8, so in a greyscale run the Biologist chip was
    visibly the lightest of three boxes the panel calls peers. Solving on printed grey
    alone is what an earlier round tried and it moved the rank onto chroma instead.

    Both can hold at once. In CIELAB the distance from white is ``(100 - L)`` and the
    chroma in quadrature, so fixing the distance AND the lightness fixes the chroma too,
    and only the hue ANGLE is then left to differ between the three. The solve is a bisect
    on how far the hue is muted: more mute is less chroma, which at a fixed distance has to
    be paid for in lightness, so the printed grey falls monotonically with it.
    """
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        base = mute(colour, mid)
        if grey_exact(tint(base, tint_for_weight(base, wt_target))) > grey_target:
            lo = mid
        else:
            hi = mid
    base = mute(colour, (lo + hi) / 2)
    return tint(base, tint_for_weight(base, wt_target)), (lo + hi) / 2


#: Solved once, read by the chip and by its glyph.
CHIP = ("biologist", "aiml", "comp")
#: One printed grey for the three chip edges, so no chip outranks its peers in a greyscale
#: run. The target is the MEDIAN of the three pure hues' own greys (139 / 109 / 147), which
#: is the smallest move off the canonical colours: the biologist's edge does not move, the
#: AI/ML edge lightens and the comp edge deepens to meet it. See the module docstring for
#: why equal grey costs the deuteranope nothing here.
EDGE_GREY = float(np.median([grey_exact(AGENT[k]) for k in CHIP]))
EDGE = {k: at_grey(AGENT[k], EDGE_GREY) for k in CHIP}
#: The fills are solved from the canonical hue on CIELAB distance from white, because that
#: is the quantity a filled area is read by, AND on one printed grey, because a greyscale
#: run reads nothing else. See ``fill_for`` for why the two can hold together and what
#: solving on either one alone put back.
#:
#: The target grey is derived, not chosen: at one distance off the page a hue is at its
#: LIGHTEST when it is not muted at all, so the common target is the darkest of the three
#: unmuted solves and the other two mute down to meet it. Picking any lighter number is
#: asking for a chip that cannot reach it.
FILL_GREY = min(grey_exact(tint(AGENT[k], tint_for_weight(AGENT[k], WEIGHT)))
                for k in CHIP)
_FILL = {k: fill_for(AGENT[k], WEIGHT, FILL_GREY) for k in CHIP}
CHIP_BG = {k: v[0] for k, v in _FILL.items()}
MUTE = {k: v[1] for k, v in _FILL.items()}
#: The glyph deepens from the chip's own EDGE, so a chip's two saturated marks are one hue.
GLYPH_INK = {k: ink_for(EDGE[k], CHIP_BG[k]) for k in CHIP}

#: The container's floor has no fill. See ``BAND_RULE_LW`` for the four rounds that solved
#: one and the measurement that took it off.

#: The chain's own ink: the three handoff arrows, the three report drops and the return
#: lane. Round 10 left these at ``STRUCT["arrow"]``, grey 132 on a 0.25 mm line, under two
#: revise lanes printing at grey 35 on a 0.34 mm line. The loop is an EXCEPTION to the
#: chain, and over about 155 mm of run it carried roughly five times the chain's weight per
#: unit length, so the first thing the eye found at 170 mm was the exception. The chain is
#: lifted and the loop lightened until the loop reads heavier by about 1.7x rather than
#: 4.2x, which is enough to mark an exception and not enough to lead the panel.
#: 116 and not round 13's 110. The dispatch is one 5.8 mm arrow now rather than a 95.7 mm
#: comb, and lifting it six levels buys the revise lanes six of their own while keeping the
#: 25-level step the report family needs. 116 is the ceiling: at 118 the row's numerals,
#: which are set in this ink on page white, print 4.54:1 against the 4.6:1 floor this panel
#: holds its chip glyphs to.
CHAIN_INK = at_grey(STRUCT["arrow"], 116.0)
#: The revise lanes carry no hue. Rounds 6 to 8 drew them in a deepened cut of the comp
#: hue; the hue named the middle chip in greyscale and, at a plain arrow's weight, the
#: outbound lane was indistinguishable from a hand-off arrow. The lanes are separated from
#: the plain arrows by weight, by a dash on the inbound one, by an open head and by a
#: printed step; they do not also need the darkest ink in the panel, which is what
#: ``STRUCT["text"]`` gave them. The endpoints name the roles. See the module docstring.
#:
#: 94 and not round 12's 85. At 85 on a 0.9 pt line the lane was the darkest and heaviest
#: line in the panel, 7.46:1 against the dispatch spine's 5.10:1, and it landed on the hub,
#: which is the box a reader starts from. The lane already has three separators the chain
#: does not — a dash, half again the weight, an open head — so the ink step was a fourth
#: that inverted the hierarchy.
#:
#: 94 and not the 100 the review asked for, because the floor underneath is not the printed
#: step but the deuteranope one: three neutral greys separate for a deuteranope by
#: ``sqrt(3)`` times their step, so ``DEUT_MIN`` of 25 needs 15 levels and 100 would leave
#: 10. 94 clears both floors with 16.
REVISE_INK = at_grey(STRUCT["text"], 100.0)
#: The report family's ink. Round 12 took it straight from ``ARTIFACT``, which is also the
#: container's border, so the mark that puts the user OUTSIDE the harness printed at the
#: same grey and the same weight as a flow arrow. The frame and the flow are different
#: claims and they are separated here: the frame goes lighter and thinner (``FRAME_INK``,
#: ``FRAME_LW``) and the flow comes up to 145. Round 15 kept a third grey for the report
#: card's edge; the card is gone and the family is one ink again.
#:
#: 145 is as dark as the family can go: it must still print ``REPORT_STEP`` levels OVER a
#: dispatch at 110, or a file write can be read as a delegation.
REPORT_INK = at_grey(STRUCT["faint"], 145.0)
#: The container's border: a frame, not a flow mark. One step lighter than the lightest
#: flow ink and drawn at ``FRAME_LW``, so the two separate by weight as well as by tone.
#: It still clears ``STRUCT_CONTRAST`` off the page, which is what makes it load-bearing.
FRAME_INK = at_grey(STRUCT["faint"], 178.0)
#: The line between the user and the hub, which carries the panel's headline relation: one
#: request goes in and one report comes out.
#:
#: Round 13 drew it in ``CHAIN_INK`` at ``ARROW_LW``: printed grey 112 on a 0.21 mm line
#: against the dispatch spine's grey 110 on the same 0.6 pt. The panel's own key says that
#: mark means work handed to a role, so a greyscale reader matching ink to grammar found
#: the dispatch mark running between a person and the hub -- and it was also the only
#: connector in the panel with no head at either end.
#:
#: It takes an ink of its own, 24 levels off the nearest family and 70 levels off the page,
#: and it is the one mark in the panel drawn with a head at BOTH ends. Nothing else is, so
#: the doubled head is itself the key: this is an exchange and not a delivery. The heads
#: are the open ones, which the panel reads as something written and read -- a request
#: typed in and a report read back are both of those -- so no fourth head shape had to be
#: drawn and no family was added, only a grey.
DIALOGUE_INK = at_grey(STRUCT["text"], 70.0)
#: How far the dialogue line must print off every other structural ink, in levels.
DIALOGUE_STEP = 20
#: How far the loop must print under a plain arrow, in 8-bit greyscale levels.
REVISE_STEP = 10
#: ...and how far the report family must print OVER one, so a file write cannot be read as
#: a dispatch. The three families print at grey 85 / 110 / 163.
REPORT_STEP = 25
#: How much more ink the revise loop may carry than the FLOW it is an exception to, over
#: the whole panel: run length times printed weight, summed over every drawn mark of each,
#: measured off the drawn geometry. Round 11 ran 20x on this measure, because the loop ran
#: 191 mm against 17.5 mm of chain.
#:
#: The flow is everything the run itself draws: the dialogue line, the hub's one dispatch,
#: the two report files, the three drops, the return lane and the leg into the user. Round
#: 13 measured the loop against the hub's dispatch alone, which was then a 95.7 mm comb;
#: with the comb gone that denominator is one 5.8 mm arrow and the ratio would say nothing.
#:
#: 1.6 and not round 14's 2.2, because the quantity changed and the number with it. Both
#: lanes are DASHED now, so the measure multiplies each lane's run by the dash's duty cycle
#: instead of counting a dashed line as a solid one: round 14 counted one dashed lane and
#: one solid lane as though both printed over their whole run, and over-stated the loop by
#: every gap in the dash. The measure lands at 1.38, so the cap comes down to meet it.
#:
#: What this cap is for is round 11's failure, where the loop ran 191 mm against 17.5 mm of
#: chain: 20x, and the two lanes were the first marks a reader found. How heavy a lane may
#: LOOK is the band on ``loop_over_chain``, which is the per-unit-of-run measure.
LOOP_INK_MAX = 1.6


def run_weight(ink, lw: float) -> float:
    """How heavily a line reads: how far its ink stands off the page times its width."""
    return (255 - grey8(ink)) * lw
#: The hub holds no key colour, and ``AGENT["orchestrator"]`` is pure black: a 0.65 pt
#: border at grey 0 running 92 mm around the widest box in the row, 35 levels darker than
#: every word in the panel and the only pure black in it. The hub is solved to the panel's
#: own text ink instead, so no mark in the panel prints darker than its type. ``main``
#: asserts that floor over every ink the panel draws.
ORC_INK = at_grey(AGENT["orchestrator"], grey_exact(STRUCT["text"]))


# --------------------------------------------------------------------------- primitives
def card(ax, x, y, w, h, fc, ec, lw=LW_EDGE, r=0.038, z=2):
    """A rounded block whose (x, y) is its visual TOP-left corner."""
    p = FancyBboxPatch((x, y), w, h, zorder=z, mutation_aspect=1,
                       boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw)
    ax.add_patch(p)
    return p


def rule(ax, p, q, color=None, lw=ARROW_LW, z=5):
    ax.plot([p[0], q[0]], [p[1], q[1]], lw=lw, zorder=z, solid_capstyle="round",
            color=color or CHAIN_INK)


def arrow(ax, p, q, z=5, color=None, lw=ARROW_LW, head=DISP_HEAD, scale=None, **kw):
    """One arrow, p to q.

    ``head`` is filled only where work is dispatched. An open head marks the revise lane
    and the report family, which are separated from each other by weight and by ink.
    ``scale`` overrides the head size for an open head, which needs more size than its own
    weight buys to stay open at all.
    """
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=head,
                                 mutation_scale=scale or (4.2 * lw / 0.5),
                                 lw=lw, color=color or CHAIN_INK, shrinkA=0,
                                 shrinkB=0, joinstyle="miter", zorder=z, **kw))


def lane(ax, pts, z=5, color=None, dash=None, lw=ARROW_LW, cap="round"):
    """A headless polyline. It joins a lane that already carries the direction.

    ``dash`` is given in POINTS and is divided by the drawn width here, because matplotlib
    multiplies a dash sequence by the line's width (``lines.scale_dashes``, default on).
    Round 8 passed (2.0, 1.2) pt straight through on a 0.5 pt line and printed half of it.
    """
    c = color or CHAIN_INK
    ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=lw, zorder=z, color=c,
            dashes=tuple(d / lw for d in dash) if dash else (None, None),
            solid_capstyle=cap, solid_joinstyle="round", dash_capstyle="butt")


def path(ax, pts, z=5, color=None, dash=None, lw=ARROW_LW, head=DISP_HEAD, cap="round",
         scale=None, head_lw=None):
    """A polyline with rounded corners, arrowheaded at its far end.

    ``head_lw`` draws the HEAD at its own weight. An open head stays open only while the
    white between a wing and the shaft survives the press, and that white is the head's
    size minus its own stroke, so a head on a heavy lane has to grow to stay open. Every
    head in this panel draws at ``ARROW_LW`` and the lane's weight is left to the lane.
    """
    c = color or CHAIN_INK
    lane(ax, pts, z=z, color=c, dash=dash, lw=lw, cap=cap)
    a, b = np.array(pts[-2], float), np.array(pts[-1], float)
    d = b - a
    n = float(np.hypot(*d)) or 1.0
    # The head's own stub never reaches back past the START of the segment it sits on. A
    # dispatch leg drops 2.16 mm onto its chip, and a fixed 0.06 in stub ran the head up
    # through the corner and left a nub hanging off the horizontal run.
    arrow(ax, tuple(b - d / n * min(0.06, 0.8 * n)), tuple(b), z, color=c,
          lw=head_lw or lw, head=head, scale=scale)


def labelled_lane(ax, fig, pts, text, f, dash=None, ink=None, lw=None, head=None,
                  lab_ink=None):
    """A lane that breaks for its own label, arrowheaded at its far end.

    *pts* is the lane's four corners and its horizontal run is ``pts[1]`` to ``pts[2]``.
    *f* places the label along that run as a fraction from the end the lane LEAVES, so the
    caller sets the label near the role the lane starts at. The break is symmetric about
    the label's drawn ink, which is measured here rather than assumed.

    The two revise lanes take the defaults. The outgoing report lane takes the report
    family's ink and weight, because the idiom belongs to the panel and not to the loop:
    a label a line breaks for cannot be read against anything but that line, which is what
    round 15 used to settle "whose word is this" for both revise lanes.
    """
    ink = REVISE_INK if ink is None else ink
    lw = LOOP_LW if lw is None else lw
    head = LOOP_HEAD if head is None else head
    # A label takes its own lane's ink where that ink is dark enough to read at 6 pt. The
    # report family prints at grey 145, which is 3.15:1 on page white and under the 4.5:1
    # small type holds, so the report's name takes the panel's text ink instead and the
    # LANE keeps its family grey. ``main`` asserts the floor over every label it draws.
    lab_ink = ink if lab_ink is None else lab_ink
    a, b, y = pts[1][0], pts[2][0], pts[1][1]
    assert pts[1][1] == pts[2][1], "a lane's label must sit on a horizontal run"
    x = a + f * (b - a)
    t = say(ax, x, y, text, fontsize=LEAD_PT, color=lab_ink)
    hw = (ink_w(fig, t) / 2 + LOOP_INSET_PAD) * (1.0 if b > a else -1.0)
    runs = (abs(x - hw - a), abs(b - x - hw))
    assert min(runs) >= LANE_RUN_MIN, (
        f"'{text}' leaves {25.4 * min(runs):.2f} mm of its own lane on one side, floor "
        f"{25.4 * LANE_RUN_MIN:.2f} mm: the words then stand off the end of the lane "
        f"rather than in it")
    # Butt caps, not round: at this weight a round cap draws a 0.16 mm bead on the stub
    # that stands off the chip, and the panel's one routing idiom is a SQUARE stub.
    lane(ax, pts[:2] + [(x - hw, y)], color=ink, dash=dash, lw=lw, cap="butt")
    path(ax, [(x + hw, y)] + pts[2:], color=ink, dash=dash, lw=lw,
         head=head, cap="butt", scale=HEAD_SCALE, head_lw=ARROW_LW)
    return t, (x - hw, x + hw)


# --------------------------------------------------------------------------- glyphs
# The three chip glyphs are one family and are drawn to one recipe: every enclosed shape is
# filled WHITE and stroked at GLYPH_LW in the deepened cut of the chip's own hue, at full
# opacity. The white ground lifts the glyph's body off the chip fill; the deepened ink
# carries the line work. Nothing here uses alpha, because an alpha fill composites to a
# lighter colour than the one ``main`` measures.
# Round 5 broke the recipe once, in glyph_motif, whose bars were solid: that one exception
# gave the last chip in the chain 2.6x the ink of the first. ``main`` now measures printed
# ink area off the canvas and holds the three to one figure.
def glyph_cell(ax, x, y, s, c):
    """A cell with an off-centre nucleus. The biologist works on cell types."""
    ax.add_patch(Circle((x, y), s * 0.46, fc="white", ec=c, lw=GLYPH_LW, zorder=3))
    ax.add_patch(Circle((x + s * 0.13, y + s * 0.09), s * 0.125, fc=c, ec="none", zorder=4))
    for dx, dy in ((-0.17, -0.10), (-0.05, 0.19), (-0.22, 0.12)):
        ax.add_patch(Circle((x + dx * s, y + dy * s), s * 0.040, fc=c, ec="none", zorder=4))
    return s * 0.46


#: Node radius, in units of s. Six stroked circles are the heaviest thing in this family,
#: so this is the knob that brings the network down to the cell's printed ink.
NET_R = 0.085


def glyph_network(ax, x, y, s, c):
    """A three-layer node graph. The AI/ML scientist works through an oracle model."""
    layers = [(-0.40, (-0.34, 0.0, 0.34)), (0.0, (-0.19, 0.19)), (0.40, (0.0,))]
    pts = [[(x + dx * s, y + dy * s) for dy in ys] for dx, ys in layers]
    for a, b in zip(pts, pts[1:]):
        for p in a:
            for q in b:
                rule(ax, p, q, color=c, lw=0.45, z=3)
    for col in pts:
        for p in col:
            ax.add_patch(Circle(p, s * NET_R, fc="white", ec=c, lw=GLYPH_LW, zorder=4))
    return s * (0.34 + NET_R)


#: The motif glyph, in units of s. MOTIF_W is half the sequence rule, MOTIF_BH is how deep
#: one hit block is, MOTIF_GAP is the white between two blocks that stack. Two rows stand
#: on each side of the sequence, so twice two depths plus one gap is the glyph's whole ink
#: height, which is what puts it on the cell's and the network's own half-height.
#:
#: A block is WIDER than it is deep. At one row each side the depth needed to fill 7 mm of
#: glyph made each block square, and five squares around a rule read as a diagram of boxes.
#: The sequence has to overhang the hits it carries. At MOTIF_W 0.54 the blocks ran to
#: within 0.15 mm of both ends of the rule and the rule disappeared between them, so the
#: glyph read as five boxes with a line somewhere behind them.
#:
#: The gap is what packs the stack. Round 10 ran it at 0.0965 against a block depth of
#: 0.180, so the white between two stacked blocks measured 0.74 mm against a 1.37 mm
#: block, 54% of the depth, and the two outer blocks floated clear of the ones they are
#: meant to pack against: four loose rectangles, not hits packed on a sequence. The gap is
#: now 14% of the depth. ``2 * MOTIF_BH + MOTIF_GAP`` is the glyph's half-height, so the
#: depth takes back what the gap gives up and the family's size assert does not move.
MOTIF_W, MOTIF_BH, MOTIF_GAP = 0.58, 0.213, 0.030
#: How far a hit must stay inside the end of the sequence rule, in units of s.
MOTIF_OVER = 0.14
#: Bare sequence rule at EACH end, in mm at the size this panel draws the glyph. Round 10
#: showed 1.18 mm at the left end and 1.73 mm at the right.
MOTIF_STUB_MM = 1.95
#: ...and how much of the rule may carry a block resting on it AND a block hanging under it
#: at the same x, where the rule is a line between two block edges and reads as their
#: shared edge rather than as the sequence they sit on. Round 10 ran 2.59 mm of an 8.84 mm
#: rule that way. The two rows that stack OUTSIDE these stand 1.8 mm off the rule and
#: cannot hide it, so they are not counted.
MOTIF_SHARE_MM = 1.6
#: How much of a stacked hit its partner in the row below may cover, as a fraction of the
#: shorter of the two. This is what stops a stack printing as one tall divided box, which
#: is what the first two attempts at this round's fix both did: pulling the hits in to buy
#: the end stubs piles them on one x, and at 0.64 (round 10), 0.82 and 1.00 the pair reads
#: as a single block with a line across it. Two hits collide over part of their length;
#: that is why the second row exists at all.
MOTIF_STACK_MAX = 0.50
#: A hit is (left edge, length, row). Rows 1 and -1 rest on the sequence and hang under it;
#: rows 2 and -2 stack outside them where two hits overlap. Every block is ONE depth, and
#: what differs between them is position and length, because that is what a motif hit has
#: on a sequence. Rounds 7 to 9 drew bars of three or four HEIGHTS on a rule instead, which
#: is a bar chart, and round 8's tick row under it supplied the axis. The glyph is this
#: panel's declared greyscale key and panels b and c draw the same role, so the misread
#: carried down the whole figure.
#: Four hits, not five. Five blocks 2.3 mm long on a 1.4 mm depth printed as five squares
#: in a pinwheel, which is a small flow diagram and not a scan. A hit on a sequence has an
#: extent, so every block here is longer than it is deep.
#:
#: The outermost edges stand at -0.3175 and +0.3175 against a rule reaching to +-0.58, so
#: 2.0 mm of bare sequence shows at each end. The four hits stand at four POSITIONS along
#: the rule: one rests on it at the left and one hangs under it at the right, each with a
#: partner stacked outside it where they collide. Two earlier arrangements of the same
#: four blocks were drawn and looked at, and both failed the same way: pulling the hits in
#: to buy the end stubs piles them on one x, and four blocks on one x print as a brick
#: wall with a line through it, whatever the gap between them.
MOTIF_HITS = ((-0.3175, 0.4000, 1), (-0.0659, 0.3834, 2),
              (-0.0659, 0.3834, -1), (-0.3175, 0.4200, -2))
#: The flattest a hit block may print, as length over depth. 1.8 and not 2.0: the three
#: numbers above cannot all hold at 2.0. A 1.62 mm block depth is set by the family's ink
#: height, 2.0 then makes every hit 3.25 mm of an 8.84 mm rule, and four of those cannot
#: both clear the ends by 2 mm and stand apart along the rule. At 1.8 a hit prints
#: 2.95 x 1.62 mm, which no reader takes for a square.
MOTIF_AR = 1.8


def glyph_motif(ax, x, y, s, c):
    """TF motif hits on a stretch of sequence. The comp biologist reads the mechanism.

    One rule is the sequence. A hit is a block of one depth resting on that rule or hanging
    under it, at the position and over the length it matched, and a second block stacks
    over the first where two hits overlap, which is how a packed annotation track resolves
    a collision. Nothing here carries a height a reader could compare, which is the whole
    repair: the same glyph drawn as bars of three heights on a ticked rule is a bar chart
    with an axis, and it says the comp biologist quantifies rather than scans.

    ``panel_fig1c.py``'s ``glyph_motif`` draws this shape for the same role at 0.125 in and
    ``panel_fig1b.py`` draws it at full size, as rectangles on tracks around one sequence.
    One shape names the role in all three panels, which is what the greyscale key needs.

    The blocks are white-filled and stroked, like the cell's body and the network's nodes.
    They used to be solid, on the argument that an outline would be the one glyph a reader
    had to hunt for; that was written when the glyph ink was the pure hue at about 2:1 on
    its own fill. The ink is now a deepened cut at 4.6:1, so a stroke resolves, and the
    solid version carried 2.6x the ink of the cell beside it.

    Two rows of blocks stand on each side of the sequence, so the glyph's ink is symmetric
    about its own centre and the function returns half of its height. All three chip glyphs
    then close on one bottom line, which ``main`` measures.
    """
    half = s * (2 * MOTIF_BH + MOTIF_GAP)
    rule(ax, (x - s * MOTIF_W, y), (x + s * MOTIF_W, y), color=c, lw=GLYPH_LW, z=3)
    rows: dict[int, list] = {}
    for dx, length, row in MOTIF_HITS:
        out = abs(row) - 1                      # how many blocks out from the sequence
        off = s * (MOTIF_BH * out + MOTIF_GAP * out + (MOTIF_BH if row > 0 else 0))
        ax.add_patch(Rectangle((x + dx * s, y - off if row > 0 else y + off),
                               length * s, s * MOTIF_BH,
                               fc="white", ec=c, lw=GLYPH_LW, zorder=4))
        rows.setdefault(row, []).append((dx, dx + length))
    assert all(a >= -MOTIF_W + MOTIF_OVER and b <= MOTIF_W - MOTIF_OVER
               for v in rows.values() for a, b in v), \
        "a motif hit reaches the end of its own sequence"
    stub = 25.4 * s * (MOTIF_W - max(abs(e) for v in rows.values() for ab in v for e in ab))
    assert stub >= MOTIF_STUB_MM, (
        f"the sequence rule shows {stub:.2f} mm bare at one end, floor {MOTIF_STUB_MM} mm: "
        f"a rule a reader cannot see past the blocks reads as their shared edge")
    # How much of the rule carries a block resting on it AND one hanging under it, where
    # the line between two block edges stops reading as the sequence. Only rows 1 and -1
    # touch the rule; rows 2 and -2 stand a block and a gap away from it.
    (a1, b1), (a2, b2) = rows[1][0], rows[-1][0]
    share = 25.4 * s * max(0.0, min(b1, b2) - max(a1, a2))
    assert share <= MOTIF_SHARE_MM, (
        f"{share:.2f} mm of the sequence carries a block on both sides at once, cap "
        f"{MOTIF_SHARE_MM} mm: the rule there is a line between two block edges and reads "
        f"as their shared edge")
    assert all(b - a >= MOTIF_AR * MOTIF_BH for v in rows.values() for a, b in v), \
        "a motif hit prints square, which reads as a box and not as an extent"
    for row, v in rows.items():
        v.sort()
        assert all(b <= c for (_, b), (c, _) in zip(v, v[1:])), \
            f"two hits on motif row {row} merge into one block"
    # A block in an outer row that overlaps nothing in the row inside it is a second track
    # floating beside the first, and a reader counts tracks rather than hits. A stack has
    # to stack on something.
    assert all(any(a < d and c < b for c, d in rows.get(row - (1 if row > 0 else -1), []))
               for row, v in rows.items() if abs(row) > 1 for a, b in v), \
        "a stacked motif hit stands over no hit"
    # ...and it must not stack on it so far that the two print as one tall divided box.
    for row, v in rows.items():
        if abs(row) == 1:
            continue
        for a, b in v:
            for c, d in rows[row - (1 if row > 0 else -1)]:
                f = max(0.0, min(b, d) - max(a, c)) / min(b - a, d - c)
                assert f <= MOTIF_STACK_MAX, (
                    f"a stacked motif hit covers {f:.2f} of the hit under it, cap "
                    f"{MOTIF_STACK_MAX}: the pair prints as one block with a line across "
                    f"it rather than as two hits that collide")
    assert set(rows) == {1, 2, -1, -2}, f"the motif scan has rows {sorted(rows)}"
    return half


def glyph_gate(ax, x_tip, y_tip, s, c, mark="?"):
    """A speech balloon: one of the two places §6 stops the run and asks the user.

    ``(x_tip, y_tip)`` is where the tail points, so the balloon is positioned by the thing
    it comes out of rather than by its own centre. The tail is filled over the balloon's
    bottom stroke and then outlined on its two free sides, so the two shapes join without a
    line running through the tail.

    The white fill starts ``COVER`` INSIDE the balloon. Round 6 started it on the bottom
    edge, which covered only the lower half of a 0.5 pt stroke straddling that edge, so a
    quarter-point line printed across the tail's mouth and the tail read as a separate
    triangle hung under a box.

    ``mark`` is "?" for ``clarify_at_start`` and "ok" for ``confirm_design_plan``, whose
    tick is DRAWN rather than set, because the panel's word budget is 25 and a Proceed or
    Modify answer is a mark and not a word.
    """
    COVER = 0.006
    w, h = s, s * 0.74
    x, y0 = x_tip + w * 0.12, y_tip - h * 1.45
    card(ax, x - w / 2, y0, w, h, "white", c, lw=0.5, r=0.028, z=3)
    tip = [(x - w * 0.32, y0 + h), (x + w * 0.06, y0 + h), (x_tip, y_tip)]
    ax.add_patch(Polygon([(tip[0][0], y0 + h - COVER), (tip[1][0], y0 + h - COVER), tip[2]],
                         closed=True, fc="white", ec="none", zorder=4))
    rule(ax, tip[0], tip[2], color=c, lw=0.5, z=5)
    rule(ax, tip[2], tip[1], color=c, lw=0.5, z=5)
    cy = y0 + h * 0.50
    if mark == "?":
        say(ax, x, cy, "?", fontsize=LEAD_PT, color=c, zorder=6)
    else:
        ax.plot([x - w * 0.20, x - w * 0.055, x + w * 0.21],
                [cy + h * 0.02, cy + h * 0.20, cy - h * 0.21],
                lw=0.6, color=c, zorder=6, solid_capstyle="round",
                solid_joinstyle="miter")
    return y0


# No document glyph in the report card. Rounds 6 to 9 drew a page with a folded corner
# beside the words "one design report", so the card said the same thing twice, and the
# glyph stood 4.6 mm tall against 2.2 mm of type: the heaviest mark in the lower half of a
# panel whose subject is the row above it. By R7 it is erased, and the words it repeated
# now stand on the card's own centre line.


# --------------------------------------------------------------------------- reused art
def keyed(pdf: Path, ink, thin_px: int = 0, fat_px: int = 0,
          dpi: int = GLYPH_DPI) -> np.ndarray:
    """Rasterise a cropped cartoon PDF and recolour its line work to *ink*.

    The crops carry the master's flat background (white, or the architecture box's cream)
    as real ink, so a straight imshow would stamp a coloured rectangle onto the panel.
    Alpha is read off the darkness of each pixel relative to that background, which turns
    flat line art into a clean stencil, and the stencil is then filled with one house
    colour. ``thin_px`` erodes that stencil and ``fat_px`` grows it, because the two crops
    were drawn at different sizes in the master: the user's crop lands here with a heavier
    stroke than the boxes beside it, and the orchestrator's with a lighter one than the
    0.6 pt the three drawn chip glyphs use. One stroke weight across the row is what
    ``fat_px`` buys, and the build reports the ink area it produces.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    png = CACHE / f"{pdf.stem}_{dpi}.png"
    if not png.exists():
        subprocess.run(["pdftocairo", "-png", "-r", str(dpi), "-singlefile",
                        str(pdf), str(png.with_suffix(""))], check=True)
    im = mpimg.imread(png).astype(float)
    rgb = im[..., :3] if im.shape[2] == 3 else (
        im[..., :3] * im[..., 3:] + (1.0 - im[..., 3:]))      # composite over white
    lm = rgb.mean(axis=2)
    bg, dark = lm[0, 0], lm.min()
    a = np.clip((bg - lm) / max(bg - dark, 1e-6), 0.0, 1.0)
    for n, op in ((thin_px, "erode"), (fat_px, "dilate")):
        if not n:
            continue
        from scipy.ndimage import grey_dilation, grey_erosion
        yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
        fp = (yy ** 2 + xx ** 2) <= n ** 2 + 0.5
        a = (grey_erosion if op == "erode" else grey_dilation)(a, footprint=fp)
    out = np.zeros(lm.shape + (4,))
    out[..., :3] = mcolors.to_rgb(ink)
    out[..., 3] = a
    return out


def stencil_stroke_pt(im: np.ndarray, w_in: float) -> float:
    """Drawn stroke weight of a line-art stencil, in points, once it is placed *w_in* wide.

    The median horizontal run of opaque pixels is the stroke crossed square-on; runs longer
    than half the stencil are a flat the glyph happens to contain and are dropped. This is
    what lets the panel hold ONE stroke weight across a row that mixes drawn glyphs with
    the author's reused art, instead of guessing an erosion and looking at it.
    """
    a = im[..., 3] > 0.5
    h, w = a.shape
    runs = []
    for r in range(h):
        i = 0
        row = a[r]
        while i < w:
            if not row[i]:
                i += 1
                continue
            j = i
            while j < w and row[j]:
                j += 1
            if j - i < w * 0.5:
                runs.append(j - i)
            i = j
    return float(np.median(runs)) * (w_in / w) * 72.0


def place(ax, im: np.ndarray, x, y_mid, w):
    """Draw a stencil centred on (x + w/2, y_mid). Returns its drawn height."""
    h = w * im.shape[0] / im.shape[1]
    ax.imshow(im, extent=(x, x + w, y_mid + h / 2, y_mid - h / 2),
              aspect="auto", origin="upper", interpolation="antialiased", zorder=4)
    return h


# --------------------------------------------------------------------------- measurement
def _grey_canvas(fig) -> np.ndarray:
    """The whole panel rendered at MEASURE_DPI, as printed 8-bit greys."""
    old = fig.get_dpi()
    fig.set_dpi(MEASURE_DPI)
    fig.canvas.draw()
    g = grey8_img(np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(float) / 255.0)
    fig.set_dpi(old)
    fig.canvas.draw()                   # restore the renderer the text measurements use
    return g


def line_grey(g: np.ndarray, box, along: str = "x") -> float:
    """The grey a drawn LINE prints at inside *box*, in panel inches.

    The darkest pixel across the line is taken at each step along it, and the median of
    those is returned. The median is the point: round 8's report card painted over the
    hub's bottom border and left 2 dark pixel columns in 740, so a minimum over the whole
    box reported grey 0 for a border printing at 163.
    """
    x0, y0, x1, y1 = box
    r0, r1 = int(round(y0 * MEASURE_DPI)), int(round(y1 * MEASURE_DPI))
    c0, c1 = int(round(x0 * MEASURE_DPI)), int(round(x1 * MEASURE_DPI))
    sl = g[r0:r1, c0:c1]
    return float(np.median(sl.min(axis=0 if along == "x" else 1)))


def dash_period(g: np.ndarray, y: float, x0: float, x1: float, ground: int = 255) -> dict:
    """The printed dash pattern of a horizontal dashed lane, in points.

    Measured along the canvas row the lane runs on, between *x0* and *x1*. Returns the
    median on-length and the median period, which is what ``LOOP_DASH`` names.
    """
    row = g[int(round(y * MEASURE_DPI)),
            int(round(x0 * MEASURE_DPI)):int(round(x1 * MEASURE_DPI))]
    m = row <= ground - INK_DROP
    runs, starts, i = [], [], 0
    while i < m.size:
        if not m[i]:
            i += 1
            continue
        j = i
        while j < m.size and m[j]:
            j += 1
        runs.append(j - i)
        starts.append(i)
        i = j
    pt = 72.0 / MEASURE_DPI
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    return dict(n=len(runs),
                on=float(np.median(runs)) * pt if runs else float("nan"),
                period=float(np.median(gaps)) * pt if gaps else float("nan"))


def head_sliver(g: np.ndarray, x: float, y_tip: float, length: float = 0.060,
                half: float = 0.050) -> dict:
    """The white left inside an OPEN arrowhead that points down the page, in inches.

    Each canvas row across the head crosses three marks: the left wing, the lane's own
    stroke, and the right wing. The two white gaps between them are what makes the head
    open rather than solid, and they are what fills first under ink spread. A row that does
    not hold exactly three marks is above the wings or at the tip, and is skipped.

    Returns the widest gap the head reaches, and how far down the head the gap stays over
    ``HEAD_SLIVER``, because the gap necessarily closes at the tip and a single widest
    reading would not see a head that is open for one row only.
    """
    c0, c1 = int(round((x - half) * MEASURE_DPI)), int(round((x + half) * MEASURE_DPI))
    gaps = []
    for r in range(int(round((y_tip - length) * MEASURE_DPI)),
                   int(round(y_tip * MEASURE_DPI))):
        m = g[r, c0:c1] <= 255 - INK_DROP
        runs, i = [], 0
        while i < m.size:
            if not m[i]:
                i += 1
                continue
            j = i
            while j < m.size and m[j]:
                j += 1
            runs.append((i, j))
            i = j
        if len(runs) == 3:
            gaps.append(min(runs[1][0] - runs[0][1], runs[2][0] - runs[1][1])
                        / MEASURE_DPI)
    if not gaps:
        return dict(widest=0.0, open_len=0.0, rows=0)
    floor = sum(1 for v in gaps if v >= HEAD_SLIVER)
    return dict(widest=max(gaps), open_len=floor / MEASURE_DPI, rows=len(gaps))


def measure(fig, zones: dict, probes: dict | None = None) -> dict:
    """Printed ink in each named zone: area in mm2, and the ink's centre of mass in inches.

    A zone is ``(x0, y_top, x1, y_bot, ground)``: a box in panel inches, and the colour the
    box sits on. A pixel counts as ink when it prints ``INK_DROP`` greyscale levels or more
    under that ground, which is how the round-5 review measured the three chips. The panel
    is one axes filling the figure with its y axis running downward, so a panel inch is a
    canvas row or column at the measuring dpi.

    The centroid is what settles a centring question. Round 6 centred the report card's
    contents by arithmetic, dropped a term, and left the group 0.85 mm off the card's own
    axis with an assert that could not see it.

    *probes* are the same canvas read a different way: ``name -> (box, along)`` for a drawn
    LINE whose printed grey is wanted, which is how the hub's four borders are compared.
    The canvas itself comes back under ``"canvas"``, for a measurement that wants the rows
    rather than a box.
    """
    g = _grey_canvas(fig)
    px = (25.4 / MEASURE_DPI) ** 2
    out = {"canvas": g}
    for k, (box, along) in (probes or {}).items():
        out[k] = dict(grey=line_grey(g, box, along))
    for k, (x0, y0, x1, y1, ground) in zones.items():
        c0, r0 = int(round(x0 * MEASURE_DPI)), int(round(y0 * MEASURE_DPI))
        sl = g[r0:int(round(y1 * MEASURE_DPI)), c0:int(round(x1 * MEASURE_DPI))]
        m = sl <= grey8(ground) - INK_DROP
        cols = np.flatnonzero(m.any(axis=0))
        rows = np.flatnonzero(m.any(axis=1))
        # The midpoint of the ink SPAN, not the pixel-weighted mean: what a reader judges
        # as "centred" is equal air on the two sides, which is what the span midpoint is.
        cx = (float(cols[0] + cols[-1]) / 2 + c0) / MEASURE_DPI if cols.size else float("nan")
        out[k] = dict(mm2=float(m.sum()) * px, cx=cx,
                      span=(float(cols[0] + c0) / MEASURE_DPI,
                            float(cols[-1] + c0) / MEASURE_DPI) if cols.size else None,
                      rows=(float(rows[0] + r0) / MEASURE_DPI,
                            float(rows[-1] + r0) / MEASURE_DPI) if rows.size else None)
    return out


def sibling_left_ink(png: Path, probe: float = 0.40) -> dict | None:
    """Leftmost ink of a sibling panel's render, in mm: its letter, then its content.

    Panels a, b and c stack into one column, so this panel's left edge is set by what the
    other two print, not by a number. Round 10 carried those numbers in a comment and in an
    f-string, and the f-string had already gone stale: it said panel b's content stood at
    1.44 mm when panel b's own render says 1.36. They are read off the siblings' current
    PNGs here instead, at whatever dpi those were written at.

    The ink is split at the first row gap: a panel letter stands alone above everything
    else, so the first band of ink rows is the letter and the rest is the content. Returns
    ``None`` when the sibling has not been rendered, because a panel must still build on
    its own.
    """
    if not png.exists():
        return None
    im = mpimg.imread(png).astype(float)
    rgb = im[..., :3] if im.shape[2] == 3 else im[..., :3] * im[..., 3:] + (1 - im[..., 3:])
    g = grey8_img(rgb)
    dpi = g.shape[1] / W
    m = (g <= 255 - INK_DROP)[:, :int(round(probe * dpi))]
    rows = np.flatnonzero(m.any(axis=1))
    if not rows.size:
        return None
    cut = next((b for a, b in zip(rows, rows[1:]) if b - a > 3), rows[-1] + 1)
    out = {}
    for k, sl in (("letter", m[:cut]), ("content", m[cut:])):
        cols = np.flatnonzero(sl.any(axis=0))
        out[k] = 25.4 * float(cols[0]) / dpi if cols.size else float("nan")
    return out


# --------------------------------------------------------------------------- blocks
def over_frac(span, j: int) -> float:
    """How much of *span* stands over chip *j*, as a fraction of the span."""
    a, b = span
    return max(0.0, min(b, BOX_X[j] + BOX_W) - max(a, BOX_X[j])) / (b - a)


def draw_frame(ax, fig):
    """The harness IS the container, and the container's border carries its name.

    ONE MARK, NOT TWO. Rounds 10 to 15 drew the harness twice: a border round everything,
    and under it a strip of its own holding the two words. The strip started as a 36-level
    fill, 5.888 x 0.165 in of flat tone for 8.6% of the panel, and four rounds were spent
    deepening that tone because it was the weakest structural mark in the figure. Round 15
    replaced the fill with two full-width rules, which was the right claim drawn at a
    hundredth of the ink and still a second compartment: 0.24 in of panel height, a fifth
    of it, for a name. The name is set INTO the top border here, the way each lane label is
    set into its own lane, and the border breaks for it. The claim is unchanged -- one
    boundary, everything inside it governed by the harness -- and the strip is gone.

    The three contents are in the caption. See the module docstring for the four rounds
    that tried to draw them: three noun phrases are 65 mm of type on a 150 mm boundary that
    spans four boxes, so they cover two boxes and leave two bare, in any order.

    The name keeps the emphasis face. It names the container rather than a box in it, and
    weight is what separates those two kinds of word everywhere else in the figure.

    The container's left border is broken where the two lanes cross it, for the same reason
    the top border breaks for the name: that border is what puts the user outside the
    harness, so a reader who takes a crossing for a junction loses the claim.
    """
    card(ax, FRAME_X, FRAME_TOP, FRAME_W, FRAME_BOT - FRAME_TOP, "none",
         FRAME_INK, lw=FRAME_LW, r=FRAME_R, z=1)
    for y in (ROW_MID, RET_Y):
        ax.plot([FRAME_X, FRAME_X], [y - BORDER_BREAK, y + BORDER_BREAK], color="white",
                lw=1.4, zorder=1.5, solid_capstyle="butt")

    # The name is marked by its weight and by nothing else. It used to be marked three
    # times over, by weight, by a half point of size and by a taller darker hairline, and
    # at print size that read as a mistake rather than as a hierarchy.
    # Set in STRUCT["text"], not muted: muted on page white at 6 pt measures under the
    # 4.5:1 floor for small type.
    tab = say(ax, BAND_X, FRAME_TOP, NAME["harness"], ha="left", fontsize=BAND_PT,
              fontfamily=EMPH_CHAIN)
    x0, y0, x1, y1 = ink_box(fig, tab)
    # The break starts where the corner arc stops being an arc, so a wider break cannot eat
    # the corner, and ends BAND_PAD past the name's drawn ink.
    brk = (max(x0 - BAND_PAD, FRAME_X + FRAME_R), x1 + BAND_PAD)
    ax.plot(list(brk), [FRAME_TOP, FRAME_TOP], color="white", lw=1.4, zorder=1.5,
            solid_capstyle="butt")
    return dict(span=(x0, x1), h=y1 - y0, brk=brk, air=x0 - brk[0])


def draw_user(ax):
    """The person who asks. Outside the container, because the harness governs the agent.

    The stencil is an OPEN bracket: a head over two shoulder legs with nothing joining
    them, and its imshow extent runs well past its last ink. Round 6 aimed the return
    arrow at that extent, up the empty gap between the legs, and the head stopped 0.51 mm
    below the legs' open ends and 2.3 mm from either of them. The last mark in "one design
    report -> the person who asked", which is half of what this panel says, landed on bare
    paper and printed as a stray arrowhead under a person.

    So the torso is closed here, with a rule drawn at the stencil's own INK bottom and
    spanning its own two legs, and the function returns that rule rather than the extent.

    The same arithmetic put the OTHER end of the clarify arrow 1.39 mm off the stencil,
    against the 0.30 mm every forward arrow in the row clears its box by, because it
    started from the stencil's box and a fixed pad. This function now also returns the
    stencil's rightmost ink on the arrow's own row, so the arrow starts one GAP_ARROW off
    drawn ink at both of its ends.
    """
    im = keyed(GLYPHS / "glyph_user_face.pdf", STRUCT["muted"], thin_px=USR_THIN)
    STROKE_PT["user"] = stencil_stroke_pt(im, USR_W)
    hp, wp = im.shape[:2]
    im[int(0.41 * hp):int(0.55 * hp), int(0.26 * wp):int(0.74 * wp), 3] = 0.0
    h = place(ax, im, USR_X, ROW_MID, USR_W)
    top = ROW_MID - h / 2
    # The mouth, lifted and shortened. Round 13 drew it at 0.472 of the stencil's box and
    # 0.26 of its width: measured on the render that put a 2.03 mm stroke 0.25 mm above the
    # dialogue line and 2.33 mm to its left, so at 170 mm the mouth and the connector read
    # as one rule with a face broken into it. It is 1.25 mm long now and sits 0.64 mm
    # higher, and the dialogue line ends in an arrowhead rather than running into the face.
    mouth_y = top + h * 0.430
    rule(ax, (USR_X + USR_W * 0.41, mouth_y), (USR_X + USR_W * 0.59, mouth_y),
         color=STRUCT["muted"], lw=0.55, z=5)
    a = im[..., 3] > 0.5
    rows = np.flatnonzero(a.any(axis=1))
    bot = top + (rows[-1] + 1) / hp * h
    cols = np.flatnonzero(a[rows[-1]])
    x0 = USR_X + cols[0] / wp * USR_W
    x1 = USR_X + (cols[-1] + 1) / wp * USR_W
    rule(ax, (x0, bot), (x1, bot), color=STRUCT["muted"], lw=0.55, z=5)
    # The stencil's rightmost ink in the band the clarify arrow runs through, so the arrow
    # can start off drawn ink rather than off the imshow box.
    band = a[int((ROW_MID - top - 0.012) / h * hp):int((ROW_MID - top + 0.012) / h * hp)]
    right = USR_X + (np.flatnonzero(band.any(axis=0))[-1] + 1) / wp * USR_W
    # The stencil is labelled. Rounds 1 to 12 left it bare on the argument that the glyph
    # says it and the word costs one of 25, and the word is worth more than that: the hub's
    # stencil draws the SAME face, one circle, two dot eyes and one straight mouth, and the
    # only marks that separate them are the hub's two antennae at 0.59 mm and the user's
    # torso bracket. The panel's one semantic boundary -- a person outside the harness, an
    # agent inside it -- was resting on 0.6 mm of hairline and the container's border, and
    # this was also the panel's one unlabelled block.
    #
    # It goes ABOVE the stencil, because below it is where the return arrow comes up on the
    # stencil's own centre line. Lower case, like the band and the card and unlike the four
    # role names: the user is not a role inside the harness.
    ink_top = top + rows[0] / hp * h
    # 0.047 in is half the drawn height of a 7 pt word, measured off this label's own ink
    # box: ``say`` centres on the y it is given and the gap below is what has to hold.
    tag = say(ax, (x0 + x1) / 2, ink_top - USER_LAB_GAP - 0.047, "user")
    return bot, (x0 + x1) / 2, right, ink_top, tag, ROW_MID - mouth_y


def glyph_col_cx(x: float) -> float:
    """Centre of the glyph column in the chip whose left edge is *x*."""
    return x + CHIP_PAD + GLYPH_COL_W / 2


def name_cx(x: float) -> float:
    """Centre of the name's half of the chip whose left edge is *x*.

    The name is centred in what the glyph column and the padding leave, so the four names
    share one offset inside their chips and no chip ends in a block of empty box.
    """
    return x + (CHIP_PAD + GLYPH_COL_W + GLYPH_LAB_GAP + BOX_W - CHIP_PAD) / 2


def draw_orchestrator(ax):
    """The hub: its face in the row's glyph column, its name beside it on the centre line.

    The stencil's imshow box is not its ink box, which is the error ``draw_user`` already
    corrects for the return arrow. Round 10 placed the face by its box and the ink stood
    0.57 mm off the word it belongs to. The face is measured here and placed on its ink, in
    both directions.

    Round 15 placed it on the row's CENTRE line rather than on a shared glyph baseline.
    With the name standing beside the glyph there is no baseline for the four to close on,
    and the hub's face is 0.9 mm shorter than a chip glyph, so bottom-aligning it would
    hang it low against its own word. ``main`` asserts the ink centres instead.

    Size stays exempt. The hub's ink is 5.6 x 6.3 mm against the chips' 7.2 to 9.0 mm wide
    by 7.2 mm tall, because a head, two eyes, a mouth and two antennae hold less line than
    a cell with four bodies: ``ORC_THIN`` already shows the stencil's stroke is the HEAVIER
    one at 0.59 pt against the family's 0.6. A column and a centre line are not size.
    """
    # White and not a tint: the hub holds no key colour, so in a black-and-white run it
    # stays page white and only the three keyed chips carry a tone. Its border takes the
    # panel's own text ink rather than pure black: see ORC_INK.
    card(ax, ORC_X, ROW_TOP, ORC_W, ROW_H, "white", ORC_INK, lw=LW_EDGE, r=0.042)
    im = keyed(GLYPHS / "glyph_orch_face.pdf", ORC_INK, thin_px=ORC_THIN)
    STROKE_PT["orchestrator"] = stencil_stroke_pt(im, ORC_FACE)
    hp, wp = im.shape[:2]
    a = im[..., 3] > 0.5
    cols, rows = np.flatnonzero(a.any(axis=0)), np.flatnonzero(a.any(axis=1))
    h = ORC_FACE * hp / wp                      # drawn height of the whole imshow box
    fx = (cols[0] + cols[-1] + 1) / 2 / wp      # the ink's own centre, as a fraction
    fy = (rows[0] + rows[-1] + 1) / 2 / hp      # ...and the same down the stencil
    ink_h = (rows[-1] + 1 - rows[0]) / hp * h
    place(ax, im, glyph_col_cx(ORC_X) - fx * ORC_FACE, ROW_MID + (0.5 - fy) * h, ORC_FACE)
    GLYPH_HALF["orchestrator"] = ink_h / 2
    return say(ax, name_cx(ORC_X), LABEL_Y, NAME["orchestrator"])


def draw_chain(ax):
    """Three chips in one row, in call order. Each one is glyph BESIDE name, on one line.

    Round 14 stacked the name under the glyph, which cost the chip the glyph's height, the
    name's height and the air between them: 15.24 mm of panel for one icon and one word.
    Side by side, the chip is its glyph plus its padding, 9.77 mm, and the name costs width
    instead, which a 170 mm row has and a 1.7 in panel does not.

    The glyph stands in a fixed column at the chip's own padding, so the four icons line up
    across the row; the name is centred in what is left. See ``GLYPH_COL_W``.

    The chip's EDGE draws heavier than the hub's because the edge is where the figure's
    colour key lives: the three fills are equalised on one CIELAB distance off the page,
    so they stand 4.9 to 20.7 sRGB units apart for a deuteranope and carry nothing, and
    the key then rides on the glyph's shape and on this line. See ``CHIP_EDGE_LW``.
    """
    out = []
    for key, glyph, x in zip(CHIP, (glyph_cell, glyph_network, glyph_motif), BOX_X):
        card(ax, x, ROW_TOP, BOX_W, ROW_H, CHIP_BG[key], EDGE[key], lw=CHIP_EDGE_LW,
             r=0.042)
        GLYPH_HALF[key] = glyph(ax, glyph_col_cx(x), GLYPH_CY, GLYPH_S[key],
                                GLYPH_INK[key])
        out.append(say(ax, name_cx(x), LABEL_Y, LABEL[key]))
    return out


def draw_row(ax, fig):
    """The run, read left to right: one dispatch into the Biologist, then two report files.

    §4.1 is a fixed pipeline in which the ORCHESTRATOR issues all three ``Task`` calls, as
    Steps 2, 3 and 4, and §4.3 says every report comes back to it through disk, each role
    reading the file the previous role wrote. No sub-agent calls another, and the three run
    one after another.

    Round 13 drew that as a COMB: one 95.7 mm spine off the hub's top edge with three legs
    dropping onto the three chips, each leg the same length, weight, grey and landing
    fraction, each ending in the same 1.06 mm filled head. That is the canonical one-to-many
    fan-out glyph. Weighted by run length times darkness it carried 10.3x the ink of the
    sequence it had to be read against, so at 170 mm a reader concluded the three sub-agents
    fire at once -- the one machine the spec forbids at its line 36 -- and, because one mark
    reached all three roles, the blocking-issue loop then said the Biologist re-runs too,
    which §4.4 says it never does. Breaking the spine three times for three numerals did not
    repair either reading: the breaks took 10.4% of the span and at 170 mm read as air
    around the numerals rather than as a path.

    So the hub draws ONE dispatch, into the Biologist, in the row itself. The filled head
    appears exactly once in the panel and it means what the key says it means. What follows
    along the row is the two report FILES of §4.3, in the report family's lighter ink and
    open head: a file written and read, not work handed over. The sequence is then the row
    read left to right, which is the direction the page is read in anyway, and the three
    numerals stand over the three arrows that start the three steps.

    Each numeral sits directly above the arrow it numbers, on page white where ``CHAIN_INK``
    prints 5.1:1. Round 13's numerals stood 1.44 to 1.82 mm from the spine segment on their
    LEFT and 2.65 to 3.01 mm from the leg they numbered, so each one bound backwards.
    """
    spans = [(ORC_X + ORC_W + GAP_ARROW, BOX_X[0] - GAP_ARROW)]
    spans += [(BOX_X[i] + BOX_W + GAP_ARROW, BOX_X[i + 1] - GAP_ARROW) for i in (0, 1)]
    # 1: the hub hands the work to the Biologist. The one filled head in the panel.
    arrow(ax, (spans[0][0], ROW_MID), (spans[0][1], ROW_MID), color=CHAIN_INK, lw=ARROW_LW)
    # 2 and 3: biologist_report.json -> ml_prediction_report.json. A file moving.
    for a, b in spans[1:]:
        arrow(ax, (a, ROW_MID), (b, ROW_MID), color=REPORT_INK, lw=REPORT_LW,
              head=REPORT_HEAD, scale=REPORT_SCALE)
    nums = [say(ax, (a + b) / 2, ROW_MID - NUM_UP, str(i + 1), fontsize=NAME_PT,
                color=STRUCT["text"])
            for i, (a, b) in enumerate(spans)]
    ink = (spans[0][1] - spans[0][0]) * run_weight(CHAIN_INK, ARROW_LW)
    ink += sum(b - a for a, b in spans[1:]) * run_weight(REPORT_INK, REPORT_LW)
    return spans, nums, ink


def draw_flow(ax, fig, user_bot, user_cx, user_right):
    """The dialogue, the two gates, the two revise lanes and the report coming back."""
    # 1. the user and the orchestrator talk before anything runs. Both ends start one
    # GAP_ARROW off drawn ink, which is what every mark in the panel does.
    #
    # It carries TWO heads and an ink of its own. Round 12 drew it with the DISPATCH
    # family's filled head at both ends, which the panel's key reads as the hub handing
    # work to the person; round 13 took the heads off and left the dispatch family's grey
    # and weight, so the panel's headline relation -- one request in, one report out -- was
    # an undirected line wearing the ink of a delegation. It takes DIALOGUE_INK and the
    # OPEN head, which the key reads as something written and read, at both ends. Nothing
    # else in the panel has two heads, so the doubled head is what marks it as an exchange.
    dlg = [(user_right + GAP_ARROW, ROW_MID), (ORC_X - GAP_ARROW, ROW_MID)]
    rule(ax, dlg[0], dlg[1], color=DIALOGUE_INK, lw=ARROW_LW)
    for a, b in (dlg, dlg[::-1]):
        arrow(ax, (a[0] + (b[0] - a[0]) * 0.5, ROW_MID), b, color=DIALOGUE_INK,
              lw=ARROW_LW, head=OPEN_HEAD, scale=HEAD_SCALE)

    # 2. the two human gates, standing ON that line.
    #
    # §6 lists two. ``clarify_at_start`` asks four questions before anything runs;
    # ``confirm_design_plan`` (default True) puts a filled plan table in front of the user,
    # Proceed or Modify, before any HIGH-risk optimization.
    #
    # Rounds 6 to 13 stood both balloons on the HUB's top edge with their tails landing on
    # the hub's own border. A balloon's tail points at the speaker, so the picture said the
    # Orchestrator asks and the Orchestrator ticks: the agent approving its own plan, where
    # the code puts a person. Round 13's comment claimed they stood over this line; on the
    # render they stood 1.14 and 7.59 mm past its right end and 7.5 to 12.2 mm above it.
    #
    # Both tails land on the line itself now, between the user's ink and the container's
    # border, so the gates stand on the one mark in the panel that touches a human and on
    # the user's side of the border that puts the person outside the harness.
    ask_tip = ROW_MID
    balloon_top = glyph_gate(ax, ASK_X, ask_tip, GATE_S, ORC_INK, "?")
    gate2_top = glyph_gate(ax, GATE_X2, ask_tip, GATE_S, ORC_INK, "ok")

    # 3. the run itself: the hub's one dispatch into the Biologist, then the two report
    # files of §4.3, read left to right and numbered 1, 2, 3. See ``draw_row``.
    spans, nums, flow_ink = draw_row(ax, fig)
    flow_ink += (dlg[1][0] - dlg[0][0]) * run_weight(DIALOGUE_INK, ARROW_LW)

    # 4. a blocking issue goes back to the ORCHESTRATOR, which re-delegates, at most twice.
    # §4.4 of the architecture doc puts the re-delegation in the hub and names the two
    # roles it re-runs: the ML coordinator, then the comp biologist. Rounds 1 to 5 drew a
    # peer-to-peer handback that bypassed the hub, which the code does not build.
    #
    # The lane carries no hue. Rounds 6 to 8 drew it in a deepened cut of the comp hue; the
    # hue named the middle chip in greyscale. It is separated from the row by its dash, by
    # its weight, by an open head and by a 16-level printed step.
    #
    # The DASH now marks the loop rather than marking this lane against the other one. See
    # ``LOOP_DASH``: round 14 spent it on the wrong distinction and the solid outbound lane
    # read as a forward dispatch that skips the Biologist.
    # The riser leaves the comp biologist's own centre line, where its report drop also
    # leaves. Moving it left to DISP_F would pull 10.5 mm of bare run off the top band and
    # it cannot: the label has to straddle the gap between the two chips §4.4 re-runs, and
    # at DISP_F the lane ends 8.2 mm past that gap, which leaves 0.46 mm of drawn lane on
    # one side of the words against the 2.03 mm floor.
    back_x = BOX_CX[2]
    back = [(back_x, ROW_TOP - GAP_ARROW), (back_x, LOOP_Y),
            (REDELEG_X, LOOP_Y), (REDELEG_X, ROW_TOP - GAP_ARROW)]
    assert back[0][0] == back[1][0], "the revise lane must leave its edge square"
    assert back[2][0] == back[3][0], "the revise lane must land on its target square"
    back_lab, back_brk = labelled_lane(ax, fig, back, LOOP_LAB["back"],
                                       LOOP_LAB_F["back"], dash=LOOP_DASH)
    # The window the dash is measured in: the long side of the broken lane, clear of the
    # label at one end and of the corner where the lane turns down onto the hub at the
    # other.
    dash_win = (REDELEG_X + 0.08, min(back_brk) - 0.05)
    back_run = (2 * (ROW_TOP - GAP_ARROW - LOOP_Y) + (back_x - REDELEG_X)
                - abs(back_brk[1] - back_brk[0]))

    # 5. ...and the hub re-delegates, which is the second lane and the one round 13 did not
    # draw. With one inbound lane and no outbound one, the only re-run the picture could
    # support was the hub's comb firing again, which reaches all three roles: §4.4 re-runs
    # the AI/ML Research Scientist and the Computational Biologist and never the Biologist.
    # The lane lands on the AI/ML chip and the report file already in the row carries the
    # re-run on to the comp biologist, which is the form the spec sketches.
    #
    # Its words carry the scope and the cap -- "re-run, max 2 rounds" -- which nothing in
    # round 13's panel did.
    #
    # DASHED, like the lane it answers. Round 14 drew it solid, on the argument that an
    # issue is reported and work is sent, and an independent reviewer traced it off the
    # hub, over the Biologist and onto the AI/ML Scientist and read a forward shortcut that
    # skips a role. That is the parallel-dispatch misreading the whole row is built to
    # deny, drawn by the one mark that exists to deny it. A reader sorting this panel's
    # lines needs one question answered -- does this run, or does it re-run -- and the dash
    # is the channel that answers it. Its foot also stands HAIRPIN from the inbound lane's
    # on the hub's top edge, so the two read as one path turning around rather than as two
    # marks that happen to touch the same box.
    fwd_x = BOX_X[1] + DISP_F * BOX_W
    fwd = [(RESTART_X, ROW_TOP - GAP_ARROW), (RESTART_X, RERUN_Y),
           (fwd_x, RERUN_Y), (fwd_x, ROW_TOP - GAP_ARROW)]
    fwd_lab, fwd_brk = labelled_lane(ax, fig, fwd, LOOP_LAB["fwd"], LOOP_LAB_F["fwd"],
                                     dash=LOOP_DASH)
    # ...and the dot that says which end this lane starts from. See LOOP_FOOT_R: the dash,
    # the open head and the word "re-run" all say what KIND of mark the lane is and none of
    # them says its direction, which is the one thing a reviewer read backwards.
    ax.add_patch(Circle((RESTART_X, ROW_TOP), LOOP_FOOT_R, fc=REVISE_INK, ec="none",
                        zorder=6))
    # ...measured on the long side of this lane, past the label and clear of the corner.
    fwd_dash_win = (max(fwd_brk) + 0.05, fwd_x - 0.08)
    fwd_run = (2 * (ROW_TOP - GAP_ARROW - RERUN_Y) + (fwd_x - RESTART_X)
               - abs(fwd_brk[1] - fwd_brk[0]))

    # 6. each role's report drops onto one lane, and the lane carries them back INTO the
    # orchestrator. _assemble_master_report() reads all three role JSONs, so all three
    # roles feed the lane, and §4.1 Step 5 puts the assembly inside the hub, so the lane
    # ends with an arrowhead on the hub's own bottom edge. Rounds 6 to 15 ran it into a
    # boxed card instead, which said the three roles pool into a document rather than into
    # the role that writes one. All three drops are arrowheaded, because round 5 drew two
    # of them headless and one not, which left two identical marks carrying no direction.
    # Every mark from here to the user is a report moving, so every one of them takes the
    # report family's ink and open head.
    drop = RET_Y - (ROW_BOT + GAP_ARROW)
    for cx in BOX_CX:
        arrow(ax, (cx, ROW_BOT + GAP_ARROW), (cx, RET_Y), color=REPORT_INK, lw=REPORT_LW,
              head=REPORT_HEAD, scale=REPORT_SCALE)
    path(ax, [(BOX_CX[2], RET_Y), (RET_IN_X, RET_Y), (RET_IN_X, ROW_BOT + GAP_ARROW)],
         color=REPORT_INK, lw=REPORT_LW, head=REPORT_HEAD, scale=REPORT_SCALE)
    flow_ink += ((3 * drop + BOX_CX[2] - RET_IN_X + drop)
                 * run_weight(REPORT_INK, REPORT_LW))

    # 7. ...and ONE report comes back out of the hub for the person who asked, carrying the
    # words the card used to carry. The two feet stand 6.3 mm apart on the hub's bottom
    # edge with bare page between them, so the lane visibly stops at the hub and a second
    # lane starts there: three reports in, one report out, which is the sentence §4.4
    # writes. The lane runs on the user's own ink centre line and stops one arrow gap under
    # the rule that closes the torso, so the head lands on drawn ink; main() measures that
    # there IS ink there.
    tip = user_bot + GAP_ARROW
    out_pts = [(RET_OUT_X, ROW_BOT + GAP_ARROW), (RET_OUT_X, RET_Y), (user_cx, RET_Y),
               (user_cx, tip)]
    rep_lab, rep_brk = labelled_lane(ax, fig, out_pts, "one design report", REPORT_LAB_F,
                                     ink=REPORT_INK, lw=REPORT_LW, head=REPORT_HEAD,
                                     lab_ink=STRUCT["text"])
    flow_ink += (drop + (RET_OUT_X - user_cx) + (RET_Y - tip)
                 - abs(rep_brk[1] - rep_brk[0])) * run_weight(REPORT_INK, REPORT_LW)
    return dict(lab=back_lab, fwd_lab=fwd_lab, gates=(balloon_top, gate2_top), ask=ask_tip,
                ret=tip, revise=(back[0], back[-1]), rerun=(fwd[0], fwd[-1]),
                dash_win=dash_win, fwd_dash_win=fwd_dash_win, spans=spans, dlg=dlg,
                runs=(back_run, fwd_run, flow_ink), nums=nums, rep_lab=rep_lab,
                drop=drop)


# --------------------------------------------------------------------------- main
def main():
    fig = plt.figure(figsize=(W, H))
    ax = ax_at(fig, 0, 0, W, H)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)                   # y grows downward, as the page is read
    ax.set_facecolor("none")

    band = draw_frame(ax, fig)
    user_bot, user_cx, user_right, user_top, user_tag, mouth_off = draw_user(ax)
    # The list keeps the row's own order, hub then chain, which is what the label asserts
    # read. All four stand on ROW_MID, so neither function needs the other's measurements.
    chips = draw_chain(ax)
    labels = [draw_orchestrator(ax)] + chips
    flow = draw_flow(ax, fig, user_bot, user_cx, user_right)
    loop_lab, fwd_lab = flow["lab"], flow["fwd_lab"]
    balloon_top, gate2_top = flow["gates"]
    ask_tip, ret_tip, dash_win = flow["ask"], flow["ret"], flow["dash_win"]
    fwd_dash_win = flow["fwd_dash_win"]
    revise_start, revise_end = flow["revise"]
    rerun_start, rerun_end = flow["rerun"]
    spans, dlg = flow["spans"], flow["dlg"]
    back_run, fwd_run, flow_ink = flow["runs"]
    nums = flow["nums"]
    rep_lab, drop_run = flow["rep_lab"], flow["drop"]

    panel_letter(fig, "a", LETTER_X / W, 1.0 - LETTER_Y / H)

    # --- the key channel. See the module docstring: panel b keys on heading SHAPE and
    # disclaims a tone key (panel_fig1b.py:935); panel c asserts its four chip fills print
    # inside 3 levels (panel_fig1c.py:617). Panel a therefore keys on shape too, carries no
    # tone rank between the three peers, and asserts both of those, not their opposite.
    assert len(set(GLYPH_SHAPE.values())) == 3, "two chips share a glyph shape"
    # The three FILLS do not survive a deuteranope: at this weight they collapse to within
    # a few RGB units of each other, which is what equalising their weight off the page
    # costs. That is why the key is the glyph shape and the saturated EDGE, and the edges
    # are what this holds: the edge is the only colour channel the panel leans on, so the
    # build asserts the edges separate for a deuteranope and reports the fills' collapse
    # rather than leaving it to be discovered in review again.
    pairs = list(combinations(CHIP, 2))
    edge_d = {f"{a}/{b}": apart(EDGE[a], EDGE[b], sim=True) for a, b in pairs}
    fill_d = {f"{a}/{b}": apart(CHIP_BG[a], CHIP_BG[b], sim=True) for a, b in pairs}
    assert min(edge_d.values()) >= DEUT_MIN, (
        f"two chip edges collapse for a deuteranope: "
        f"{({k: round(v, 1) for k, v in edge_d.items()})}")
    # The three roles are peers, so the EDGES carry no tone rank either. Round 8 held the
    # fills to 7 printed levels and left the edges at 139 / 109 / 147, which put the rank
    # the fill rule exists to kill straight back on a 0.65 pt line running 92 mm per chip.
    edge_grey = {k: grey8(EDGE[k]) for k in CHIP}
    edge_spread = max(edge_grey.values()) - min(edge_grey.values())
    assert edge_spread <= TONE_RANK_MAX, (
        f"the chip edges carry a tone rank: {edge_grey}")
    edge_white = {k: contrast(EDGE[k], "white") for k in CHIP}
    assert min(edge_white.values()) >= STRUCT_CONTRAST, (
        f"a chip edge stands under {STRUCT_CONTRAST}:1 off the page: "
        f"{({k: round(v, 2) for k, v in edge_white.items()})}")
    wts = {k: weight(CHIP_BG[k]) for k in CHIP}
    chrom = {k: chroma(CHIP_BG[k]) for k in CHIP}
    greys = {k: grey8(CHIP_BG[k]) for k in CHIP}
    bg = {"page": 255}
    spread = max(greys.values()) - min(greys.values())
    # The ground a chip sits on is the page, everywhere: the harness has no fill and no
    # strip of its own, so the three chips print against white and against nothing else,
    # and the question round 10 asked -- whether a chip could be told from the band it
    # stands on -- is gone with the fill. The boundary still has to enclose the row.
    assert FRAME_TOP < ROW_TOP and ROW_BOT < FRAME_BOT, (
        "the chip row stands outside the harness's own boundary")
    bg_gap = min(abs(v - 255) for v in greys.values())
    assert max(wts.values()) - min(wts.values()) <= 0.5, (
        f"one chip outweighs its peers: {({k: round(v, 1) for k, v in wts.items()})}")
    assert spread <= FILL_RANK_MAX, (
        f"the chip fills carry a tone rank: {greys}, spread {spread} against "
        f"{FILL_RANK_MAX}. Panel c holds its four role chips inside 3 levels and these "
        f"three are peers in the same figure")
    assert bg_gap >= 14, f"a chip sits on the page in greyscale: {greys} {bg}"

    # The glyph is the key, so it must be the strongest mark on its chip, not the weakest.
    ratios = {k: contrast(GLYPH_INK[k], CHIP_BG[k]) for k in GLYPH_INK}
    key_gap = {k: greys[k] - grey8(GLYPH_INK[k]) for k in CHIP}
    assert min(ratios.values()) >= GLYPH_CONTRAST - 0.05, (
        f"a chip glyph is fainter than its chip: {({k: round(v, 2) for k, v in ratios.items()})}")
    assert min(key_gap.values()) >= 14, f"a glyph does not print off its chip: {key_gap}"

    # One contrast standard for every line that carries structure, applied to all of them
    # rather than to the ones that happened to be noticed.
    struct_ratio = {"dialogue": contrast(DIALOGUE_INK, "white"),
                    "frame": contrast(FRAME_INK, "white"),
                    "dispatch": contrast(CHAIN_INK, "white"),
                    "revise lane": contrast(REVISE_INK, "white"),
                    "hub": contrast(ORC_INK, "white"),
                    "report path": contrast(REPORT_INK, "white")}
    weak = {k: round(v, 2) for k, v in struct_ratio.items() if v < STRUCT_CONTRAST}
    assert not weak, f"a structural mark stands under {STRUCT_CONTRAST}:1 off the page: {weak}"
    # No mark this panel chooses a colour for prints darker than the panel's own type.
    # Round 10 drew the hub's border in AGENT["orchestrator"], pure black, 35 levels under
    # every word in the panel and the only pure black in it, and a reader scanning a 170 mm
    # row found one black box before the sequence of three the panel is about.
    #
    # The panel LETTER is the one exception and is not this panel's to set: it comes from
    # ``agstyle.panel_letter`` and prints at grey 0 in all three panels of the figure. It
    # is measured off the canvas below and reported rather than asserted.
    inks = {"hub": grey8(ORC_INK), "dialogue": grey8(DIALOGUE_INK),
            "revise lane": grey8(REVISE_INK),
            "dispatch": grey8(CHAIN_INK), "frame": grey8(FRAME_INK),
            "report path": grey8(REPORT_INK),
            "glyph": min(grey8(v) for v in GLYPH_INK.values())}
    type_grey = grey8(STRUCT["text"])
    darkest = {k: v for k, v in inks.items() if v < type_grey}
    assert not darkest, (
        f"a mark prints darker than the panel's own type at grey {type_grey}: {darkest}")
    # The revise loop is the one mechanism this panel adds beyond a straight chain, so it
    # has to print DARKER than the arrows that carry no special meaning, not merely clear
    # of the page. Contrast against white cannot see that; the printed step can.
    revise_step = grey8(CHAIN_INK) - grey8(REVISE_INK)
    assert revise_step >= REVISE_STEP, (
        f"the revise lane prints {revise_step} levels under a plain arrow, "
        f"floor {REVISE_STEP}: grey {grey8(REVISE_INK)} against {grey8(CHAIN_INK)}")
    # ...and the report family prints OVER a dispatch by at least as much, because the
    # thing a reader must not do is take a file write for a delegation. Round 11 drew
    # delegation, hand-off and report-out with one glyph at one weight in one grey.
    report_step = grey8(REPORT_INK) - grey8(CHAIN_INK)
    assert report_step >= REPORT_STEP, (
        f"the report path prints {report_step} levels over a dispatch, floor "
        f"{REPORT_STEP}: grey {grey8(REPORT_INK)} against {grey8(CHAIN_INK)}")
    assert REPORT_HEAD.startswith("->"), (
        f"the report path must not take the dispatch's filled head: {REPORT_HEAD}")
    # The FRAME is not a flow mark. Round 12 drew the container's border, the band's top
    # rule, the two in-row report arrows, the three drops, the return lane and the leg into
    # the user at one grey and one weight, and the border is what puts the user outside the
    # harness. The two are separated on both channels a greyscale print keeps.
    frame_step = grey8(FRAME_INK) - grey8(REPORT_INK)
    assert frame_step >= 20, (
        f"the container's border prints {frame_step} levels off the lightest flow mark "
        f"({grey8(FRAME_INK)} against {grey8(REPORT_INK)}): a reader cannot tell the frame "
        f"from an arrow")
    assert FRAME_LW < REPORT_LW, (
        f"the frame draws at {FRAME_LW} pt against the flow's {REPORT_LW} pt")
    # No mark that is not a dispatch may carry a bigger arrowhead than a dispatch does.
    # Round 12's revise head measured 2.03 mm against a dispatch head's 1.06 mm and its
    # report heads 2.37 mm, so the two families that carry no delegation carried the
    # panel's two largest arrowheads. One mutation scale for all three, and the width is
    # what differs. ``head_mm`` is the drawn outer width: two wings plus the stroke.
    def head_mm(hw, lw):
        return 25.4 * (2 * hw * HEAD_SCALE + lw) / 72.0
    head_w = {"dispatch": head_mm(DISP_HEAD_W, ARROW_LW),
              "open (dialogue, revise, report)": head_mm(OPEN_HEAD_W, ARROW_LW)}
    head_ratio = {k: v / head_w["dispatch"] for k, v in head_w.items()}
    big = {k: round(v, 2) for k, v in head_ratio.items() if v > HEAD_RATIO_MAX}
    assert not big, (
        f"an arrowhead outweighs the dispatch head it is read against: {big} against "
        f"{HEAD_RATIO_MAX} ({({k: round(v, 2) for k, v in head_w.items()})} mm)")
    # ...and a head may not be most of the arrow it sits on. Round 12's drops carried
    # 2.37 mm of head on 2.20 mm of run, so the mark read as a chevron and not an arrow.
    #
    # EVERY arrow that carries the one open head is measured, not only the report drop.
    # Round 15 held this rule on the report drops alone, and the two revise lanes then
    # dropped 2.21 mm onto their chips with the same 0.92 mm head: 42% of the arrow, on the
    # one mark whose direction a reviewer read backwards. Both gaps are derived from the
    # rule now (``V_GAP``), so the shortest open-head arrow in the panel meets it exactly.
    rep_head_len = 25.4 * HEAD_LEN
    open_runs = {"report drop": drop_run,
                 "report lane into the hub": drop_run,
                 "report lane into the user": RET_Y - ret_tip,
                 "blocking issue onto the hub": ROW_TOP - GAP_ARROW - LOOP_Y,
                 "re-run onto the AI/ML chip": ROW_TOP - GAP_ARROW - RERUN_Y,
                 "dialogue": (dlg[1][0] - dlg[0][0]) / 2}
    fat = {k: round(25.4 * v, 2) for k, v in open_runs.items()
           if HEAD_LEN > v / HEAD_MAX_F + 1e-9}
    assert not fat, (
        f"the open head is {rep_head_len:.2f} mm on arrows that run {fat} mm, over the "
        f"1/{HEAD_MAX_F:.0f} a head may take of the arrow it sits on")
    # The three families must also separate for a deuteranope, which for three neutral
    # greys is the same question as the printed step, and is asserted rather than assumed.
    fam_deut = {"revise/dispatch": apart(REVISE_INK, CHAIN_INK, sim=True),
                "report/dispatch": apart(REPORT_INK, CHAIN_INK, sim=True)}
    assert min(fam_deut.values()) >= DEUT_MIN, (
        f"two arrow families collapse for a deuteranope: "
        f"{({k: round(v, 1) for k, v in fam_deut.items()})}")
    revise_deut = fam_deut["revise/dispatch"]
    # The loop marks an EXCEPTION to the chain, so it is heavier; it does not lead the
    # panel, so it is not heavier by much. The quantity is weight per unit of run: how far
    # the ink stands off the page times how wide the line draws. Round 10 ran the loop at
    # 4.2x the chain on this measure and the two lanes were the first marks the eye found.
    _run_weight = run_weight
    loop_over_chain = _run_weight(REVISE_INK, LOOP_LW) / _run_weight(CHAIN_INK, ARROW_LW)
    assert 1.3 <= loop_over_chain <= 2.2, (
        f"the revise loop carries {loop_over_chain:.1f}x the chain's weight per unit of "
        f"run: under 1.3 it stops marking an exception, over 2.2 it leads the panel")
    # Per unit of run is half the question. Round 11 passed that band at 1.9x and still led
    # the panel, because the loop ran 191 mm of lane against the chain's 17.5 mm of arrow:
    # 20x the ink over the whole page. What a reader's eye lands on first is total ink, so
    # that is measured too, off the drawn geometry rather than off a count of marks.
    #
    # The denominator is the whole FLOW -- the dialogue line, the hub's dispatch, the two
    # report files, the three drops, the return lane and the leg into the user -- summed as
    # run times printed weight. Round 13 measured the two lanes against the hub's dispatch
    # alone, which was a 95.7 mm comb and is now one 5.8 mm arrow.
    # ...and a dashed lane does not print over its whole run. Round 14 counted both lanes
    # as solid while only one of them was, which over-stated the loop by half the gaps in
    # the dash; both are dashed now, so the duty cycle applies to the whole loop and the
    # measure can be honest about it. The flow is solid and takes no such factor.
    duty = LOOP_DASH[0] / sum(LOOP_DASH)
    loop_ink = duty * (back_run + fwd_run) * _run_weight(REVISE_INK, LOOP_LW)
    loop_over_chain_total = loop_ink / flow_ink
    assert loop_over_chain_total <= LOOP_INK_MAX, (
        f"the revise loop carries {loop_over_chain_total:.2f}x the flow it is an exception "
        f"to, over the whole panel ({25.4 * (back_run + fwd_run):.0f} mm of lane), cap "
        f"{LOOP_INK_MAX}: the exception then leads the panel")
    # The three chip edges carry the panel's only colour key, so they are given width; the
    # hub's border is dark instead of wide. The two must come out comparable, or the row of
    # four boxes reads as one heavy box and three light ones.
    edge_run = {"hub": _run_weight(ORC_INK, LW_EDGE),
                "chip": _run_weight(EDGE[CHIP[0]], CHIP_EDGE_LW)}
    edge_ratio = edge_run["hub"] / edge_run["chip"]
    assert edge_ratio <= EDGE_WEIGHT_MAX, (
        f"the hub's border outweighs a chip's by {edge_ratio:.2f}x per unit of run "
        f"({edge_run}), cap {EDGE_WEIGHT_MAX}")
    # Weight and head shape are the two channels that do NOT depend on colour at all.
    assert LOOP_LW >= 1.4 * ARROW_LW, (
        f"the revise lanes draw at {LOOP_LW} pt against a plain arrow's {ARROW_LW} pt")
    assert LOOP_HEAD.startswith("->"), (
        f"the revise lanes must not take the plain arrow's filled head: {LOOP_HEAD}")
    # The lanes carry NO hue, so nothing about them can name the wrong role in a greyscale
    # print. The roles are named by where the lanes stand, which the geometry asserts
    # below: the inbound lane on the comp biologist's own centre line, the outbound one on
    # the AI/ML chip's.
    assert chroma(REVISE_INK) <= 0.05, (
        f"the revise lanes carry a hue that cannot name a role in greyscale: "
        f"chroma {chroma(REVISE_INK):.3f}")
    # The harness is ONE mark now: the container's border, which breaks for its name. Four
    # of the panel's vertical terms are derived from the drawn height of a 6 pt label, so
    # that height is measured on the render rather than trusted. A font change would
    # otherwise move the type inside a stack sized for the old one.
    assert abs(band["h"] - TYPE_H) <= 0.004, (
        f"the harness's name draws {25.4 * band['h']:.2f} mm tall against the "
        f"{25.4 * TYPE_H:.2f} mm four of this panel's vertical terms are derived from")
    # ...and the break the border makes for it has to leave the name air on the side where
    # the corner arc stops it, or the name reads as hung off the corner.
    assert band["air"] >= BAND_AIR_MIN, (
        f"the harness's name stands {25.4 * band['air']:.2f} mm off the cut end of the "
        f"border it is set into, floor {25.4 * BAND_AIR_MIN:.2f} mm")
    assert band["brk"][0] >= FRAME_X + FRAME_R - 1e-9, (
        "the break for the harness's name eats the container's top-left corner")

    # The three glyphs are a family: matching ink HEIGHTS and matching printed ink AREA.
    # Round 5 asserted the height alone, and the motif's solid bars then carried 2.6x the
    # cell's ink inside a matching height, which put the rank back on the last chip.
    # The window is the GLYPH COLUMN, not the chip: with the name standing beside the glyph
    # a window that spanned the chip would weigh the word as glyph ink. It runs the full
    # depth of the chip inside its border, because the glyph is what fills that depth, and
    # stops ZPAD short of the name on its right.
    #
    # ZPAD has to clear the chip's border on the left and the name on the right, and the
    # name is the nearer of the two: GLYPH_LAB_GAP is 1.5 mm and the smallest left padding
    # is CHIP_PAD at 1.3 mm.
    ZPAD = 0.020
    zy0, zy1 = ROW_TOP + 0.015, ROW_BOT - 0.015
    zones = {k: (glyph_col_cx(BOX_X[i]) - GLYPH_COL_W / 2 - ZPAD, zy0,
                 glyph_col_cx(BOX_X[i]) + GLYPH_COL_W / 2 + ZPAD, zy1, CHIP_BG[k])
             for i, k in enumerate(CHIP)}
    zones["orchestrator"] = (glyph_col_cx(ORC_X) - GLYPH_COL_W / 2 - ZPAD, zy0,
                             glyph_col_cx(ORC_X) + GLYPH_COL_W / 2 + ZPAD, zy1, "white")
    # A 0.024 in square directly ABOVE where the return arrow stops. If it holds no ink,
    # the head is pointing at paper, which is what round 6 shipped.
    zones["return target"] = (user_cx - 0.012, ret_tip - 0.025,
                              user_cx + 0.012, ret_tip - 0.001, "white")
    # The harness's NAME, measured inside the break its border makes for it so the border
    # itself cannot be counted as the name's ink. The window is inset 0.004 in past the
    # break's two butt ends and runs a type height either side of the border's own line.
    zones["band"] = (band["brk"][0] + 0.004, max(0.0, FRAME_TOP - TYPE_H),
                     band["brk"][1] - 0.004, FRAME_TOP + TYPE_H, "white")
    # The panel's leftmost ink, and the leftmost ink of everything under the panel letter.
    # Both have to land where panel b's and panel c's do, because the three stack into one
    # column: see the module docstring.
    #
    # The split between the two windows follows the drawn ink rather than a row of the
    # layout: the panel letter stands alone at the top left and the word "user" is the next
    # thing down that column, so the split is one gap above the word. Round 14 split at
    # ROW_TOP - 0.10, which was safely between them when the row started 13 mm down and is
    # 0.5 mm from the word now that it starts at 10.
    split = ink_box(fig, user_tag)[1] - 0.020
    zones["letter"] = (0.0, 0.0, 0.30, split, "white")
    zones["left content"] = (0.0, split, 0.30, H, "white")
    # Each of the row's three numerals, over the arrow it numbers and on page white. The
    # window stops above the arrow, so what it holds is the type and not the line.
    for i, (a, b) in enumerate(spans):
        zones[f"num {i + 1}"] = ((a + b) / 2 - 0.055, ROW_MID - NUM_UP - 0.060,
                                 (a + b) / 2 + 0.055, ROW_MID - NUM_UP + 0.060, "white")
    # Both ends of the dialogue line, in the 0.9 mm before each one stops. A bare line
    # prints the 0.21 mm stroke across this window and an arrowhead prints about 1.4 mm,
    # which is how the build sees that the line is the panel's one two-headed mark. Round
    # 13 used the same window to prove the opposite.
    zones["dialogue hub"] = (ORC_X - GAP_ARROW - 0.036, ROW_MID - 0.050,
                             ORC_X - GAP_ARROW - 0.002, ROW_MID + 0.050, "white")
    zones["dialogue user"] = (dlg[0][0] + 0.002, ROW_MID - 0.050,
                              dlg[0][0] + 0.036, ROW_MID + 0.050, "white")
    probes = {
        # The hub's own border, sampled on the edge the two report lanes touch and on the
        # edge nothing touches. One box, one grammar: these two must print the same. Round
        # 15's card shared the bottom edge and round 8 drew the card last, which left the
        # hub printing grey 163 along the bottom and grey 0 on the other three sides.
        "hub bottom": ((ORC_X + 0.15, ROW_BOT - 0.005,
                        ORC_X + ORC_W - 0.15, ROW_BOT + 0.005), "x"),
        "hub left": ((ORC_X - 0.005, ROW_TOP + 0.15,
                      ORC_X + 0.005, ROW_BOT - 0.15), "y"),
    }
    m = measure(fig, zones, probes)
    area = {k: m[k]["mm2"] for k in zones}
    chip_area = [area[k] for k in CHIP]
    chip_half = [GLYPH_HALF[k] for k in CHIP]
    mean_area = sum(chip_area) / 3
    area_err = max(abs(a - mean_area) for a in chip_area) / mean_area
    # The drawn ink BOX of each chip glyph: how wide the mark is, and where its bottom
    # falls. Round 7 held the half-height and the ink area and still shipped a motif 85%
    # wider than the cell and 0.9 mm off its baseline.
    g_w = {k: m[k]["span"][1] - m[k]["span"][0] for k in CHIP}
    g_bot = {k: m[k]["rows"][1] for k in CHIP}
    g_cy = {k: (m[k]["rows"][0] + m[k]["rows"][1]) / 2 for k in CHIP}
    g_ink_half = {k: (m[k]["rows"][1] - m[k]["rows"][0]) / 2 for k in CHIP}
    mean_w = sum(g_w.values()) / 3
    w_err = max(abs(v - mean_w) for v in g_w.values()) / mean_w
    bot_err = max(g_bot.values()) - min(g_bot.values())
    # The two reused stencils were drawn at a different size in the master, so the row has
    # one stroke weight only if they are eroded to it. Measured off the stencil, not judged
    # by eye: round 5 read the hub as "drawn thin" when it was in fact the heaviest stroke
    # in the row, and a dilation aimed at its ink area took it to 1.3 pt.
    off = {k: round(v, 2) for k, v in STROKE_PT.items() if abs(v - GLYPH_LW) > STROKE_TOL}
    assert not off, f"a reused stencil is off the row's {GLYPH_LW} pt stroke: {off}"
    assert max(chip_half) - min(chip_half) <= GLYPH_HALF_TOL, (
        f"the chip glyphs are not one size: {({k: round(GLYPH_HALF[k], 3) for k in CHIP})}")
    assert area_err <= GLYPH_AREA_TOL, (
        f"one chip glyph outweighs its peers by {100 * area_err:.0f}% of ink: "
        f"{({k: round(area[k], 2) for k in CHIP})} mm2")
    assert w_err <= GLYPH_W_TOL, (
        f"one chip glyph is {100 * w_err:.0f}% off the family's drawn width: "
        f"{({k: round(25.4 * v, 2) for k, v in g_w.items()})} mm")
    assert bot_err <= GLYPH_BOT_TOL, (
        f"the three chip glyphs do not stand on one baseline: "
        f"{({k: round(25.4 * v, 2) for k, v in g_bot.items()})} mm spread "
        f"{25.4 * bot_err:.2f} mm")
    # ROW_H is derived from GLYPH_INK_HALF, so the glyph the derivation was written against
    # has to be the one that renders. Without this the chip could be sized for a glyph that
    # is no longer the tallest and the padding would come out uneven without anything
    # firing: the chip's two paddings would still be equal, because both are CHIP_PAD.
    half_off = max(abs(v - GLYPH_INK_HALF) for v in g_ink_half.values())
    assert half_off <= GLYPH_HALF_TOL, (
        f"a chip glyph draws {25.4 * 2 * max(g_ink_half.values()):.2f} mm of ink deep "
        f"against the {25.4 * 2 * GLYPH_INK_HALF:.2f} mm ROW_H is derived from: "
        f"{({k: round(25.4 * 2 * v, 2) for k, v in g_ink_half.items()})} mm")
    # The four marks in the row stand on ONE line, and with the name beside the glyph that
    # line is the row's centre rather than a baseline under it. Measured off the canvas for
    # all four, hub included: round 10 placed the face by the stencil's imshow box and its
    # ink came out 1.2 mm off the row and 0.57 mm off the word it belongs to.
    row_cy = dict(g_cy, orchestrator=(m["orchestrator"]["rows"][0]
                                      + m["orchestrator"]["rows"][1]) / 2)
    cy_off = {k: v - ROW_MID for k, v in row_cy.items()}
    assert max(abs(v) for v in cy_off.values()) <= GLYPH_BOT_TOL, (
        f"a row glyph stands off the row's centre line: "
        f"{({k: round(25.4 * v, 2) for k, v in cy_off.items()})} mm, cap "
        f"{25.4 * GLYPH_BOT_TOL:.2f} mm")
    # ...and in x each one stands in the glyph column its chip's name is set beside.
    col_off = {k: m[k]["cx"] - glyph_col_cx(BOX_X[i]) for i, k in enumerate(CHIP)}
    col_off["orchestrator"] = m["orchestrator"]["cx"] - glyph_col_cx(ORC_X)
    hub_cx_off = col_off["orchestrator"]
    assert max(abs(v) for v in col_off.values()) <= GLYPH_CX_TOL, (
        f"a row glyph stands off its own column: "
        f"{({k: round(25.4 * v, 2) for k, v in col_off.items()})} mm, cap "
        f"{25.4 * GLYPH_CX_TOL:.2f} mm")

    # The harness's name must read as the BOUNDARY's name, not as a label on a box inside
    # it. It is set into the top border at the container's own inset, and what is asserted
    # is that it stands there and that no part of it reaches a chip or shares a column edge
    # with the hub. Measured on the canvas, not on the arithmetic that placed the string.
    band_span = m["band"]["span"]
    band_x_off = band_span[0] - BAND_X
    band_over = [over_frac(band_span, j) for j in range(3)]
    # Round 11 asserted the three CHIPS only, so the hub was exempt and the name landed
    # under it, left-aligned to the hub's own left edge to 0.1 mm: a reader scanning that
    # column read Orchestrator, one design report, knowledge harness. The hub is measured
    # here too.
    band_hub = max(0.0, min(band_span[1], ORC_X + ORC_W) - max(band_span[0], ORC_X)) \
        / (band_span[1] - band_span[0])
    assert abs(band_x_off) <= BAND_X_TOL, (
        f"the harness's name starts {25.4 * band_x_off:+.2f} mm off its own left "
        f"stop at {25.4 * BAND_X:.1f} mm")
    assert max(band_over) == 0.0, (
        f"the harness's name stands over a chip: {[round(v, 2) for v in band_over]}")
    assert band_span[1] <= BOX_X[0], (
        f"the harness's name reaches the chip row: ends {band_span[1]:.3f} in")
    assert ORC_X - band_span[0] >= BAND_OFF_HUB, (
        f"the harness's name starts {25.4 * (ORC_X - band_span[0]):.2f} mm left of the "
        f"hub's edge, floor {25.4 * BAND_OFF_HUB:.2f} mm: at less than that the two share "
        f"a column edge and the name reads as the hub's word")
    # ...and the name shares the top band of the panel with the outbound lane's label, so
    # where the two overlap in x they have to clear each other in y by enough that they do
    # not print as two lines of one block. A 6 pt line set solid is TYPE_H apart.
    fwd_box = ink_box(fig, fwd_lab)
    band_lab_x = min(band_span[1], fwd_box[2]) - max(band_span[0], fwd_box[0])
    band_lab_y = fwd_box[1] - (FRAME_TOP + TYPE_H / 2)
    assert band_lab_x <= 0 or band_lab_y >= TYPE_H, (
        f"the harness's name and '{fwd_lab.get_text()}' overlap by "
        f"{25.4 * band_lab_x:.2f} mm in x and clear each other by only "
        f"{25.4 * band_lab_y:.2f} mm in y, under the {25.4 * TYPE_H:.2f} mm a 6 pt line "
        f"set solid would take: the two print as one two-line block")

    # The report's own name stands where the card stood, under the hub that assembles it,
    # set into the lane that carries the report out. It may not straddle the container's
    # left border, because that border is what puts the user outside the harness.
    rep_box = ink_box(fig, rep_lab)
    rep_over = [over_frac((rep_box[0], rep_box[2]), j) for j in range(3)]
    rep_hub = (max(0.0, min(rep_box[2], ORC_X + ORC_W) - max(rep_box[0], ORC_X))
               / (rep_box[2] - rep_box[0]))
    assert max(rep_over) == 0.0, (
        f"the report's name stands over a chip: {[round(v, 2) for v in rep_over]}")
    assert rep_hub >= 0.90, (
        f"the report's name stands {rep_hub:.2f} over the hub that assembles it, floor "
        f"0.90: the card it replaces stood at the hub's own width")
    assert not (rep_box[0] < FRAME_X < rep_box[2]), (
        f"the report's name straddles the container's border at {FRAME_X:.3f} in: "
        f"{rep_box[0]:.3f}-{rep_box[2]:.3f} in")
    assert rep_box[3] <= FRAME_BOT - TYPE_CLEAR + 0.004, (
        f"the report's name stands {25.4 * (FRAME_BOT - rep_box[3]):.2f} mm off the "
        f"container's bottom border, floor {25.4 * TYPE_CLEAR:.2f} mm")

    # The hub is a box with four sides of one colour. Round 15's report card shared its
    # bottom edge, so that one line was drawn twice and the later stroke won it; round 8
    # drew the card last and the hub printed grey 163 along the bottom against grey 0 on
    # the left, which at 170 mm reads as a box with one side open. Nothing shares the edge
    # now and the two report lanes stop GAP_ARROW off it, which is what this measures.
    # Sampled off the canvas on both edges, as the median of the darkest pixel.
    hub_edge = {k: m[k]["grey"] for k in ("hub bottom", "hub left")}
    hub_off = abs(hub_edge["hub bottom"] - hub_edge["hub left"])
    assert hub_off <= 6, (
        f"the hub's borders print at different greys: bottom {hub_edge['hub bottom']:.0f}, "
        f"left {hub_edge['hub left']:.0f}")

    # BOTH revise lanes' dashes, measured off the canvas. matplotlib scales a dash sequence
    # by the line width, so round 8's (2.0, 1.2) pt on a 0.5 pt line printed at half size:
    # 0.59 mm period against the 1.13 mm the constant names.
    #
    # The dash is the channel that separates the LOOP from the flow, which is the question
    # round 14 got wrong by spending it on the two lanes instead: its outbound lane was
    # solid and read as a forward dispatch skipping a role. So it is measured on both lanes
    # and the two are required to print the SAME period. One solid lane in this pair is the
    # defect, and a build that measures only the dashed one cannot see it.
    want = sum(LOOP_DASH) / 72.0
    dashes = {"blocking issue": dash_period(m["canvas"], LOOP_Y, *dash_win),
              "re-run": dash_period(m["canvas"], RERUN_Y, *fwd_dash_win)}
    dash = dashes["blocking issue"]
    dash_err = max(abs(v["period"] / 72.0 - want) / want for v in dashes.values())
    thin_win = {k: v["n"] for k, v in dashes.items() if v["n"] < 8}
    assert not thin_win, f"a dash window holds {thin_win} marks, too few to measure"
    assert dash_err <= LOOP_DASH_TOL, (
        f"a revise lane's dash prints at "
        f"{({k: round(v['period'], 2) for k, v in dashes.items()})} pt against the "
        f"{72 * want:.2f} pt LOOP_DASH names, {100 * dash_err:.0f}% off")
    lane_period = [v["period"] for v in dashes.values()]
    assert max(lane_period) - min(lane_period) <= 0.25, (
        f"the two revise lanes print different dashes "
        f"({[round(v, 2) for v in lane_period]} pt): they are one circuit and a reader "
        f"sorts this panel's lines by whether they are dashed")

    # The three panels of Figure 1 stack into one column, so this panel's leftmost ink has
    # to start where panel b's and panel c's do. Round 8 set the letter 4.34 pt in against
    # their 1.44 and 1.93, and the user stencil 2.07 mm in against their 1.44 and 1.36.
    # The two windows below are the siblings' own measurements, and ``sibling_left_ink``
    # re-reads them off the siblings' current renders at build time rather than leaving
    # them in a comment to go stale: round 10's print claimed panel b's content stood at
    # 1.44 mm when its render says 1.36.
    left_ink = {"letter": m["letter"]["span"][0], "content": m["left content"]["span"][0]}
    siblings = {k: sibling_left_ink(OUT / f"panel_fig1{k}.png") for k in ("b", "c")}
    lz = zones["letter"]
    letter_grey = float(m["canvas"][int(lz[1] * MEASURE_DPI):int(lz[3] * MEASURE_DPI),
                                    int(lz[0] * MEASURE_DPI):int(lz[2] * MEASURE_DPI)].min())
    assert EDGE_INK[0] <= left_ink["letter"] <= EDGE_INK[1], (
        f"the panel letter starts {25.4 * left_ink['letter']:.2f} mm in, outside the "
        f"{25.4 * EDGE_INK[0]:.2f}-{25.4 * EDGE_INK[1]:.2f} mm its siblings start in")
    assert CONTENT_INK[0] <= left_ink["content"] <= CONTENT_INK[1], (
        f"the panel's content starts {25.4 * left_ink['content']:.2f} mm in, outside the "
        f"{25.4 * CONTENT_INK[0]:.2f}-{25.4 * CONTENT_INK[1]:.2f} mm its siblings start in")

    # The revise loop goes back to the hub, because that is the role that re-delegates, and
    # comes out at the AI/ML chip, because §4.4 names AI/ML and comp biologist as the two
    # roles that re-run. The report file already in the row carries the second one.
    assert ORC_X < REDELEG_X < ORC_X + ORC_W, "the inbound revise lane misses the hub"
    assert ORC_X < RESTART_X < ORC_X + ORC_W, "the outbound revise lane misses the hub"
    assert BOX_X[2] < revise_start[0] < BOX_X[2] + BOX_W, (
        f"the revise loop leaves at {revise_start[0]:.3f} in, not on the comp biologist")
    # The loop's SCOPE, which round 13 drew nowhere. §4.4 re-delegates the AI/ML Research
    # Scientist and the Computational Biologist and never the Biologist, so the outbound
    # lane has to land on the AI/ML chip and on nothing else. With one inbound lane and no
    # outbound one, the only re-run the panel could support was the hub's comb firing
    # again, which reached all three roles.
    assert BOX_X[1] < rerun_end[0] < BOX_X[1] + BOX_W, (
        f"the re-run lane lands at {rerun_end[0]:.3f} in, off the AI/ML chip at "
        f"{BOX_X[1]:.3f}-{BOX_X[1] + BOX_W:.3f} in: §4.4 re-delegates that role first")
    assert rerun_end[0] > BOX_X[0] + BOX_W, (
        "the re-run lane reaches the Biologist, the one role §4.4 never re-runs")

    # The ROW is a sequence, not a fan-out. §4.1 issues three Task calls in order and §4.3
    # passes each report through disk, so exactly ONE mark leaves the hub for a role and
    # the rest of the row is files moving. Round 13 drew a comb: one spine with three
    # matched legs onto the three chips, which is the picture of a parallel dispatch, and
    # the spec forbids that machine at its line 36.
    assert len(spans) == 3, f"the row draws {len(spans)} arrows, not three"
    for i, (a, b) in enumerate(spans):
        left = ORC_X + ORC_W if i == 0 else BOX_X[i - 1] + BOX_W
        assert left < a < b < BOX_X[i], (
            f"row arrow {i + 1} runs {a:.3f}-{b:.3f} in, outside the gap it crosses")
    # ...and each numeral stands over the arrow that starts its own step, on page WHITE
    # where CHAIN_INK prints 5.1:1. Round 12 set them inside the chips at 3.44-3.71:1,
    # under the 4.6:1 this panel holds its chip glyphs to; round 13 put them in the breaks
    # of the spine, 1.44-1.82 mm from the run on their LEFT and 2.65-3.01 mm from the leg
    # they numbered, so each one bound backwards.
    # The numerals take the panel's TEXT ink, not the dispatch ink. In CHAIN_INK, numerals 2
    # and 3 wear the colour of a delegation while standing over the two marks that are file
    # writes. A numeral is a word, so it takes the ink every other word in the panel takes.
    num_ratio = contrast(STRUCT["text"], "white")
    assert num_ratio >= GLYPH_CONTRAST, (
        f"the row's numerals print {num_ratio:.2f}:1 on their ground, under the "
        f"{GLYPH_CONTRAST}:1 this panel holds its chip glyphs to")
    num_off = [abs(m[f"num {i + 1}"]["cx"] - (a + b) / 2) for i, (a, b) in enumerate(spans)]
    assert max(num_off) <= 0.010, (
        f"a numeral stands {25.4 * max(num_off):.2f} mm off the centre of the arrow it "
        f"numbers: {[round(25.4 * v, 2) for v in num_off]} mm")
    num_bot = max(m[f"num {i + 1}"]["rows"][1] for i in range(3))
    num_clear = ROW_MID - num_bot
    assert num_clear >= NUM_CLEAR, (
        f"a numeral stands {25.4 * num_clear:.2f} mm over the arrow it numbers, floor "
        f"{25.4 * NUM_CLEAR:.2f} mm")
    num_area = [area[f"num {i + 1}"] for i in range(3)]
    assert min(num_area) > 0, f"a row numeral drew no ink: {num_area}"
    # ...and no numeral stands over a chip, which would make it that chip's word.
    num_over = [max(over_frac(m[f"num {i + 1}"]["span"], j) for j in range(3))
                for i in range(3)]
    assert max(num_over) == 0.0, (
        f"a row numeral stands over a chip: {[round(v, 2) for v in num_over]}")

    # Nothing in the panel crosses anything. The inbound lane's riser comes down LEFT of
    # where the outbound lane's riser goes up, so the outbound lane's horizontal run never
    # reaches the inbound one.
    assert REDELEG_X < RESTART_X, "the two revise lanes cross over the hub"
    assert LOOP_Y < RERUN_Y < ROW_TOP, "the two lanes are not stacked clear of the row"
    # ...and they must not print as one doubled rule, which is what 1.87 mm bought in
    # round 7. They share a grey, a weight and a dash, so three other things separate them:
    # the two labels, the heads pointing opposite ways, and this gap.
    assert RERUN_Y - LOOP_Y >= LOOP_SEP, (
        f"the two revise lanes run {25.4 * (RERUN_Y - LOOP_Y):.2f} mm apart, floor "
        f"{25.4 * LOOP_SEP:.2f} mm")
    # The CAP is round 15's, and it replaces "the outbound lane sits with the chip row".
    # That rule was written when the outbound lane was solid and the two lanes were
    # different kinds of mark. They are one circuit now, so what they have to read as is a
    # PAIR, and round 14's 5.97 mm apart with 2.54 mm to the row read as the row's two
    # topmost marks rather than as one loop. It also took 11.1 mm of a 43 mm panel.
    assert RERUN_Y - LOOP_Y <= LOOP_SEP_MAX, (
        f"the two revise lanes run {25.4 * (RERUN_Y - LOOP_Y):.2f} mm apart, cap "
        f"{25.4 * LOOP_SEP_MAX:.2f} mm: they are one circuit and have to read as a pair")
    # ...and the gap that is left under them is what a lane's own arrowhead needs to drop
    # through. Round 14 carried this number in a comment on RERUN_Y and asserted nothing.
    assert ROW_TOP - RERUN_Y - GAP_ARROW >= LANE_DROP_MIN - 1e-9, (
        f"a revise lane drops {25.4 * (ROW_TOP - RERUN_Y - GAP_ARROW):.2f} mm onto its "
        f"chip, floor {25.4 * LANE_DROP_MIN:.2f} mm: under that the head sits in the "
        f"corner and merges with the horizontal run")
    assert rerun_end[0] < revise_start[0], (
        f"the re-run lane's riser at {rerun_end[0]:.3f} in stands right of the inbound "
        f"lane's at {revise_start[0]:.3f} in, so the two cross")
    # The two feet turn around on the hub's own top edge. That is the second repair to the
    # misreading the dash fixes: a path that visibly doubles back on a box cannot be read
    # as a shortcut running forward past one. Round 14 stood them 4.3 mm apart on a 31.6 mm
    # edge, which reads as two separate marks touching the same box.
    hairpin = RESTART_X - REDELEG_X
    assert HAIRPIN[0] <= hairpin <= HAIRPIN[1], (
        f"the loop's two feet stand {25.4 * hairpin:.2f} mm apart on the hub's edge, "
        f"outside {25.4 * HAIRPIN[0]:.2f}-{25.4 * HAIRPIN[1]:.2f} mm: under that they "
        f"print as one doubled riser, over it they stop reading as one turn")
    # ...and the outbound lane carries a DOT where it leaves that edge. The dash, the open
    # head and the word "re-run" all say what kind of mark the lane is; none of them says
    # which end it starts from, which is what a reviewer read backwards. A tail mark and an
    # arrowhead give a line one reading. It may not outweigh the head it is paired with.
    foot_mm = 25.4 * 2 * LOOP_FOOT_R
    assert foot_mm <= 0.5 * head_w["open (dialogue, revise, report)"], (
        f"the revise lane's tail dot is {foot_mm:.2f} mm against a "
        f"{head_w['open (dialogue, revise, report)']:.2f} mm arrowhead: a tail may not "
        f"outweigh the mark that carries the direction")
    # The stack has TWO gaps and each is derived from what it has to hold, so the rhythm
    # a reader sees is two numbers and not four. EDGE_GAP is a border against a label set
    # into the lane nearest it; V_GAP is a lane against the box it drops an arrowhead on.
    # Round 15 ran one number for all three of its joins, chosen as the larger of two
    # floors plus a little, and the arrowhead floor it was meant to clear was written in
    # inches rather than derived from the head.
    v_gaps = {"frame to revise lane": (LOOP_Y - FRAME_TOP, EDGE_GAP),
              "re-run lane to row": (ROW_TOP - RERUN_Y, V_GAP),
              "row to return lane": (RET_Y - ROW_BOT, V_GAP),
              "return lane to frame": (FRAME_BOT - RET_Y, EDGE_GAP)}
    off = {k: round(25.4 * v, 2) for k, (v, want) in v_gaps.items()
           if abs(v - want) > 1e-9}
    assert not off, (
        f"a structural gap is off the {25.4 * EDGE_GAP:.2f} mm / {25.4 * V_GAP:.2f} mm "
        f"the stack is derived from: {off} mm")

    # The return arrow lands on drawn ink. Round 6 ended it in the empty gap under the
    # user's torso, 0.51 mm below the stencil's open legs, which is where half this
    # panel's message stopped.
    assert area["return target"] > 0, (
        f"the return arrow stops at {ret_tip:.3f} in with no ink above it")

    # Both balloons come out of the DIALOGUE LINE: their tails land on it, not on a box.
    assert ask_tip == ROW_MID, (
        f"a balloon's tail stops {25.4 * (ROW_MID - ask_tip):.2f} mm off the dialogue "
        f"line instead of landing on it")

    # The four row labels sit on one line, and so does everything else in the row.
    ys = {t.get_position()[1] for t in labels}
    assert len(ys) == 1, f"the four row labels are off one baseline: {ys}"
    lab_box = [ink_box(fig, t) for t in labels]
    lab_w = max(b[2] - b[0] for b in lab_box)
    # Each name's own ink is centred on the row's centre line, which is where the glyph
    # beside it stands. ``say`` centres on the y it is given, but a word with no descender
    # does not fill its box symmetrically, so the drawn ink is what is measured.
    lab_cy_off = max(abs((b[1] + b[3]) / 2 - ROW_MID) for b in lab_box)
    assert lab_cy_off <= 0.012, (
        f"a row name stands {25.4 * lab_cy_off:.2f} mm off the row's centre line, where "
        f"the glyph beside it stands")
    # The chip's air is CHIP_PAD on all four sides by construction, which the vertical
    # assert above already holds. Across, the widest name has to leave LAB_SLACK_MIN inside
    # its own half of the chip, or the row needs a wider box and GAP is what pays.
    name_span = BOX_W - 2 * CHIP_PAD - GLYPH_COL_W - GLYPH_LAB_GAP
    lab_slack = (name_span - lab_w) / 2
    assert lab_slack >= LAB_SLACK_MIN, (
        f"the widest row name is {lab_w:.3f} in in a {name_span:.3f} in space and leaves "
        f"{25.4 * lab_slack:.2f} mm on each side, floor {25.4 * LAB_SLACK_MIN:.2f} mm: "
        f"the name then reads as filling its chip rather than sitting in it")
    # ...and nothing in a chip may reach its border. Measured on the two marks that could:
    # the glyph column's own ink at the left and the widest name at the right.
    chip_air = min([m[k]["span"][0] - BOX_X[i] for i, k in enumerate(CHIP)]
                   + [BOX_X[i] + BOX_W - b[2] for i, b in enumerate(lab_box[1:])])
    assert chip_air >= CHIP_PAD - 0.006, (
        f"a chip's content stands {25.4 * chip_air:.2f} mm off its own border, floor "
        f"{25.4 * CHIP_PAD:.2f} mm")

    # Each label is set INTO its own lane, so neither can be read against the container's
    # border nor against the other lane. Each has to sit on the lane it names, and the two
    # must not print as one two-line block.
    #
    # A label is read against the box under it, so what matters is WHICH box. A revise
    # lane's label may stand on the two chips §4.4 re-runs, up to LAB_OVER_MAX, and on the
    # Biologist not at all. Round 10 held one cap, at 0.60, and shipped "re-run, max 2
    # rounds" with 0.40 of its width over the Biologist: the one role §4.4 does not re-run,
    # and the measured 0.40 passed the only cap there was.
    lane_boxes = {"back": ink_box(fig, loop_lab), "fwd": ink_box(fig, fwd_lab)}
    lane_y = {"back": LOOP_Y, "fwd": RERUN_Y}
    lane_over = {}
    for k, box in lane_boxes.items():
        t = (loop_lab if k == "back" else fwd_lab).get_text()
        assert box[1] < lane_y[k] < box[3], f"'{t}' does not sit on the lane it labels"
        over = [over_frac((box[0], box[2]), j) for j in range(3)]
        lane_over[k] = over
        own = [over[j] for j in LANE_CHIPS[k]]
        foreign = {CHIP[j]: round(over[j], 2) for j in range(3)
                   if j not in LANE_CHIPS[k] and over[j] > LAB_FOREIGN_MAX}
        assert max(own) <= LAB_OVER_MAX, (
            f"'{t}' stands over {max(own):.2f} of one chip the loop re-runs, cap "
            f"{LAB_OVER_MAX}: at that fraction the words read as the chip's name")
        assert not foreign, (
            f"'{t}' stands over a chip its loop does not re-run: {foreign} against "
            f"{LAB_FOREIGN_MAX}. A reader pairs a label with the box under it, and that "
            f"box is the wrong role")
    # The inbound label straddles the gap between the two chips its loop re-runs, because
    # a label wholly inside one chip's column is read as that chip's word.
    own_back = [lane_over["back"][j] for j in LANE_CHIPS["back"]]
    assert min(own_back) > 0.0, (
        f"'{loop_lab.get_text()}' stands over one chip only "
        f"({[round(v, 2) for v in lane_over['back']]}), so it reads as that chip's word "
        f"rather than as the loop's")
    # The outbound label stands over no chip at all, on the one stretch of its own run that
    # is clear of the row: what is under it is the HUB, which is the box §4.4 puts the
    # re-delegation in, so the box under the words is the right answer to whose word it is.
    hub_span = lane_boxes["fwd"]
    lab_hub = (max(0.0, min(hub_span[2], ORC_X + ORC_W) - max(hub_span[0], ORC_X))
               / (hub_span[2] - hub_span[0]))
    assert lab_hub >= 0.60, (
        f"'{fwd_lab.get_text()}' stands {lab_hub:.2f} over the hub it names, floor 0.60")
    # EDGE_GAP is half a label plus TYPE_CLEAR, so this comes out at TYPE_CLEAR exactly
    # when the type draws the height the stack is derived from.
    to_frame = lane_boxes["back"][1] - FRAME_TOP
    assert to_frame >= TYPE_CLEAR - 0.004, (
        f"the loop label stands {25.4 * to_frame:.2f} mm off the container's border, "
        f"floor {25.4 * TYPE_CLEAR:.2f} mm")
    assert lane_boxes["back"][3] < RERUN_Y, (
        f"the inbound lane's label reaches the outbound lane at {RERUN_Y:.3f} in")
    assert lane_boxes["fwd"][1] > LOOP_Y, (
        f"the outbound lane's label reaches the inbound lane at {LOOP_Y:.3f} in")
    # The two labels stand 5.97 mm apart in y and would read as one two-line block if they
    # also shared a column, so they are kept off one another in x.
    lab_x_overlap = (min(lane_boxes["back"][2], lane_boxes["fwd"][2])
                     - max(lane_boxes["back"][0], lane_boxes["fwd"][0]))
    assert lab_x_overlap <= 0, (
        f"the two lane labels overlap by {25.4 * lab_x_overlap:.2f} mm in x and print as "
        f"one two-line block")

    # Two gates, because §6 lists two, and BOTH stand on the DIALOGUE LINE. A gate is a
    # gate because a human answers it, and a balloon's tail points at who is speaking.
    # Rounds 6 to 13 stood both balloons on the hub's top edge, so the picture said the
    # Orchestrator asks its own questions and ticks its own plan. They stand on the one
    # mark in the panel that touches a person, outside the container's border, on the
    # user's side of it.
    gate_span = {k: (x - 0.38 * GATE_S, x + 0.62 * GATE_S)
                 for k, x in (("ask", ASK_X), ("plan", GATE_X2))}
    for k, (a, b) in gate_span.items():
        assert user_right < a and b < FRAME_X, (
            f"the {k} balloon stands {25.4 * a:.1f}-{25.4 * b:.1f} mm, outside the "
            f"{25.4 * user_right:.1f}-{25.4 * FRAME_X:.1f} mm between the user's ink and "
            f"the container's border: a gate stands on the mark that touches the human, "
            f"and a balloon straddling that border breaks what puts the user outside the "
            f"harness")
    assert balloon_top > FRAME_TOP, "a gate balloon reaches above the container's top"
    gate_gap = gate_span["plan"][0] - gate_span["ask"][1]
    assert gate_gap >= GATE_SEP, (
        f"the two gates stand {25.4 * gate_gap:.2f} mm apart, floor "
        f"{25.4 * GATE_SEP:.2f} mm: they print as one two-chamber balloon")
    assert ASK_X < GATE_X2, "the two gates are drawn out of the order §6 fires them in"
    # ...and the pair has to clear the word that names the user, which stands above the
    # stencil in the same band of page.
    tag_right = ink_box(fig, user_tag)[2]
    assert gate_span["ask"][0] - tag_right >= 0.010, (
        f"the clarify balloon stands {25.4 * (gate_span['ask'][0] - tag_right):.2f} mm "
        f"off the word 'user'")

    # The dialogue line carries a head at BOTH ends and nothing else in the panel does, so
    # the doubled head is what marks it as an exchange rather than a delivery. Round 13
    # drew it bare, in the dispatch family's grey at the dispatch family's weight, which
    # the panel's own key reads as work handed to a role. Measured at both ends, not
    # asserted from the call: a bare line prints the 0.21 mm stroke across these windows.
    dlg_h = {k: m[f"dialogue {k}"]["rows"][1] - m[f"dialogue {k}"]["rows"][0]
             for k in ("hub", "user")}
    assert min(dlg_h.values()) >= 0.030, (
        f"an end of the dialogue line prints "
        f"{({k: round(25.4 * v, 2) for k, v in dlg_h.items()})} mm tall, which is a bare "
        f"line and not an arrowhead: the panel then leaves its headline relation "
        f"undirected")
    # ...and it wears an ink of its own. Round 13 drew it at printed grey 112 against the
    # dispatch spine's 110 on the same 0.6 pt line, so a greyscale reader matching ink to
    # the panel's own grammar found the dispatch mark running between a person and the hub.
    dlg_steps = {k: abs(grey8(DIALOGUE_INK) - grey8(v)) for k, v in
                 (("dispatch", CHAIN_INK), ("revise", REVISE_INK),
                  ("report", REPORT_INK), ("frame", FRAME_INK))}
    assert min(dlg_steps.values()) >= DIALOGUE_STEP, (
        f"the dialogue line prints {min(dlg_steps.values())} levels off another family "
        f"({dlg_steps}), floor {DIALOGUE_STEP}: a reader matching ink to the key then "
        f"reads it as that family")
    # The user's mouth and the dialogue line must not print as one rule broken by a face.
    # Round 13 drew a 2.03 mm mouth stroke 0.25 mm above the line and 2.33 mm to its left.
    assert mouth_off >= 0.024, (
        f"the user's mouth stands {25.4 * mouth_off:.2f} mm off the dialogue line's own "
        f"row, floor 0.61 mm: the two then read as one rule with a face broken into it")

    # The user is labelled, and the word stands clear of the stencil it names.
    tag_box = ink_box(fig, user_tag)
    tag_gap = user_top - tag_box[3]
    assert tag_gap >= USER_LAB_GAP - 0.004, (
        f"the user's label stands {25.4 * tag_gap:.2f} mm off the stencil's ink, floor "
        f"{25.4 * USER_LAB_GAP:.2f} mm")
    assert tag_box[1] > FRAME_TOP, "the user's label reaches above the container's top"

    # The open head is the third channel that separates a revise lane from a plain arrow,
    # and it exists only while the white inside it survives the press. Round 9's head was
    # 0.47 mm open at its widest and under 0.25 mm over most of its length, which fills
    # under ink spread and prints as the solid head every plain arrow carries. Measured off
    # the canvas, the way the dash period is.
    # Every open head in the panel is now ONE head at one weight, so there is one floor
    # rather than a second, lower one written to let a smaller head through. Round 12 ran
    # the report heads at 2.37 mm and the revise head at 2.03 mm; both are 1.42 mm here,
    # and the white inside them has to survive the press at that size or the open head
    # stops saying anything the filled one does not.
    heads = {"blocking issue": head_sliver(m["canvas"], *revise_end),
             "re-run": head_sliver(m["canvas"], *rerun_end)}
    heads.update({f"report {i}": head_sliver(m["canvas"], cx, RET_Y)
                  for i, cx in enumerate(BOX_CX)})
    thin = {k: round(25.4 * v["widest"], 2) for k, v in heads.items()
            if v["widest"] < HEAD_SLIVER}
    assert not thin, (
        f"an open arrowhead prints solid: widest white sliver {thin} mm against the "
        f"{25.4 * HEAD_SLIVER:.2f} mm floor")

    # Every word in the panel stands on page white or on a chip fill, and both are light,
    # so the ground is the page except inside a chip -- where GLYPH_CONTRAST already holds
    # the glyph and the names are set in the panel's own text ink at 15.8:1.
    faint = {t: round(contrast(c, "white"), 2) for t, c in INKS
             if contrast(c, "white") < TYPE_CONTRAST}
    assert not faint, (
        f"type prints under {TYPE_CONTRAST}:1 on the page it stands on: {faint}")
    assert len(WORDS) <= 25, f"word budget blown: {len(WORDS)} words {WORDS}"
    assert min(SIZES) >= TINY, f"type floor broken: {min(SIZES)} pt"
    for f in ("glyph_orch_face.pdf", "glyph_user_face.pdf"):
        assert (GLYPHS / f).stat().st_size > 0, f

    paths = save_all(fig, OUT / "panel_fig1a")
    print(f"  panel {W:.3f} x {H:.3f} in")
    print(f"  {len(WORDS)} drawn words (cap 25), type {min(SIZES)}-{max(SIZES)} pt")
    print(f"  {' '.join(WORDS)}")
    print(f"  key channel: glyph shape {GLYPH_SHAPE}; glyph ink stands {key_gap} "
          f"levels off its own chip")
    print(f"  deuteranope: chip EDGES stand "
          f"{({k: round(v, 1) for k, v in edge_d.items()})} apart (floor {DEUT_MIN}), "
          f"chip FILLS stand {({k: round(v, 1) for k, v in fill_d.items()})} apart and "
          f"carry no key -- the fills do not separate for a deuteranope either, which is "
          f"why the caption clause is 'the three roles are keyed by glyph shape' with no "
          f"'in greyscale' qualifier: one sentence has to cover the black-and-white print "
          f"AND the colour-blind reader of the colour PDF")
    print(f"  chip EDGE greys {edge_grey} spread {edge_spread} (cap {TONE_RANK_MAX}), "
          f"solved to {EDGE_GREY:.1f} from the pure hues' "
          f"{({k: grey8(AGENT[k]) for k in CHIP})}; "
          f"{({k: mcolors.to_hex(EDGE[k]) for k in CHIP})}")
    print(f"  chip FILL greys {greys} spread {spread} (no tone rank, cap {FILL_RANK_MAX}, "
          f"solved to {FILL_GREY:.1f}); page {bg['page']}, nearest chip {bg_gap} levels "
          f"off it. Every chip stands on page white: the container's floor has no fill")
    print(f"  chip weight off the page {({k: round(v, 1) for k, v in wts.items()})}, "
          f"chroma {({k: round(v, 3) for k, v in chrom.items()})}, "
          f"mute {({k: round(v, 3) for k, v in MUTE.items()})} "
          f"(one CIELAB distance AND one printed grey; only the hue angle differs)")
    print(f"  glyph contrast on its chip {({k: round(v, 2) for k, v in ratios.items()})}")
    print(f"  glyph ink area {({k: round(v, 2) for k, v in area.items()})} mm2, "
          f"chips agree to {100 * area_err:.1f}% (cap {100 * GLYPH_AREA_TOL:.0f}%)")
    print(f"  glyph half-heights {({k: round(v, 3) for k, v in GLYPH_HALF.items()})}")
    print(f"  glyph ink half-height {({k: round(25.4 * v, 2) for k, v in g_ink_half.items()})}"
          f" mm against the {25.4 * GLYPH_INK_HALF:.2f} mm ROW_H is derived from, "
          f"{25.4 * half_off:.2f} mm off (cap {25.4 * GLYPH_HALF_TOL:.2f})")
    print(f"  glyph ink width {({k: round(25.4 * v, 2) for k, v in g_w.items()})} mm, "
          f"agree to {100 * w_err:.1f}% (cap {100 * GLYPH_W_TOL:.0f}%); bottoms "
          f"{({k: round(25.4 * v, 2) for k, v in g_bot.items()})} mm, spread "
          f"{25.4 * bot_err:.2f} mm (cap {25.4 * GLYPH_BOT_TOL:.2f} mm)")
    print(f"  reused stencil stroke {({k: round(v, 2) for k, v in STROKE_PT.items()})} pt "
          f"against the row's {GLYPH_LW} pt")
    print(f"  row on ONE line: glyph in a {25.4 * GLYPH_COL_W:.1f} mm column at the chip's "
          f"{25.4 * CHIP_PAD:.2f} mm padding, name centred in the {25.4 * name_span:.1f} mm "
          f"left over with {25.4 * lab_slack:.2f} mm each side of the widest (floor "
          f"{25.4 * LAB_SLACK_MIN:.2f}); nearest content to a chip border "
          f"{25.4 * chip_air:.2f} mm; every mark on the centre line to "
          f"{({k: round(25.4 * v, 2) for k, v in cy_off.items()})} mm and in its own "
          f"column to {({k: round(25.4 * v, 2) for k, v in col_off.items()})} mm "
          f"(caps {25.4 * GLYPH_BOT_TOL:.2f} / {25.4 * GLYPH_CX_TOL:.2f}); hub ink "
          f"{25.4 * (m['orchestrator']['span'][1] - m['orchestrator']['span'][0]):.2f} x "
          f"{25.4 * 2 * GLYPH_HALF['orchestrator']:.2f} mm, size exempt")
    ms = GLYPH_S["comp"]
    m_edge = max(abs(dx) for dx, ln, _ in MOTIF_HITS for dx in (dx, dx + ln))
    m_share = max(0.0, min(MOTIF_HITS[0][0] + MOTIF_HITS[0][1],
                           MOTIF_HITS[2][0] + MOTIF_HITS[2][1])
                  - max(MOTIF_HITS[0][0], MOTIF_HITS[2][0]))
    print(f"  motif glyph: rule {25.4 * 2 * MOTIF_W * ms:.2f} mm, hit "
          f"{25.4 * min(ln for _, ln, _ in MOTIF_HITS) * ms:.2f} x "
          f"{25.4 * MOTIF_BH * ms:.2f} mm (flattest {MOTIF_AR}:1), stub "
          f"{25.4 * ms * (MOTIF_W - m_edge):.2f} mm each end (floor {MOTIF_STUB_MM}), "
          f"{25.4 * ms * m_share:.2f} mm of rule blocked on both sides "
          f"(cap {MOTIF_SHARE_MM})")
    print(f"  harness: ONE mark. '{NAME['harness']}' is set INTO the container's top "
          f"border, which breaks {25.4 * band['brk'][0]:.1f}-{25.4 * band['brk'][1]:.1f} "
          f"mm for it; ink {25.4 * band_span[0]:.1f}-{25.4 * band_span[1]:.1f} mm, "
          f"{25.4 * band_x_off:+.2f} mm off its own left stop (cap "
          f"{25.4 * BAND_X_TOL:.2f} mm), {25.4 * band['air']:.2f} mm off the cut end "
          f"(floor {25.4 * BAND_AIR_MIN:.2f}), over the chips {band_over}, over the hub "
          f"{band_hub:.2f} and starting {25.4 * (ORC_X - band_span[0]):.2f} mm left of "
          f"the hub's edge (floor {25.4 * BAND_OFF_HUB:.2f} mm). It clears "
          f"'{fwd_lab.get_text()}' by {25.4 * band_lab_y:.2f} mm in y on "
          f"{25.4 * max(0.0, band_lab_x):.2f} mm of shared x (floor {25.4 * TYPE_H:.2f} "
          f"where they overlap). Round 15 spent 0.24 in of panel on a strip of its own "
          f"for these two words; the three contents are in the caption")
    print(f"  type: {len(INKS)} strings, all at or over {TYPE_CONTRAST}:1 on their "
          f"ground; faintest "
          f"{min(round(contrast(c, 'white'), 2) for _, c in INKS):.2f}:1. Round 16 set "
          f"the report's name in the report family's grey 145 at 3.15:1")
    print(f"  structural marks off the page "
          f"{({k: round(v, 2) for k, v in struct_ratio.items()})} :1 "
          f"(floor {STRUCT_CONTRAST}); printed greys {inks}, none under the panel's own "
          f"type at {type_grey}; the panel letter prints {letter_grey:.0f}, which is "
          f"agstyle.panel_letter's and is the same in panels b and c")
    print(f"  height {25.4 * H:.2f} mm, every term derived: margins "
          f"{25.4 * FRAME_TOP:.2f} + {25.4 * M_BOT:.2f}, border to lane "
          f"{25.4 * EDGE_GAP:.2f} x2 (half a 6 pt label plus {25.4 * TYPE_CLEAR:.2f}), "
          f"lane to lane {25.4 * LOOP_SEP:.2f}, lane to box {25.4 * V_GAP:.2f} x2 "
          f"({HEAD_MAX_F:.0f} x {25.4 * HEAD_LEN:.2f} mm of head plus "
          f"{25.4 * GAP_ARROW:.2f}), row {25.4 * ROW_H:.2f}. Round 15 ran "
          f"{25.4 * 1.331633:.2f} mm: {100 * (1 - H / 1.331633):.0f}% off. What stops it "
          f"going further is the row at {100 * ROW_H / H:.0f}% of the panel, and the "
          f"glyph family's {25.4 * 2 * GLYPH_INK_HALF:.2f} mm of ink inside it is pinned "
          f"by MOTIF_STUB_MM")
    print(f"  arrow families: dialogue grey {grey8(DIALOGUE_INK)} at {ARROW_LW} pt with "
          f"an open head at BOTH ends, dispatch grey {grey8(CHAIN_INK)} at {ARROW_LW} pt "
          f"with a FILLED head, revise grey {grey8(REVISE_INK)} at {LOOP_LW} pt with an "
          f"open head, BOTH dashed, report grey {grey8(REPORT_INK)} at "
          f"{REPORT_LW} pt with the SAME open head; steps {revise_step} and {report_step} "
          f"levels (floors {REVISE_STEP}, {REPORT_STEP}), dialogue {dlg_steps} (floor "
          f"{DIALOGUE_STEP}), deuteranope "
          f"{({k: round(v, 0) for k, v in fam_deut.items()})} (floor {DEUT_MIN})")
    print(f"  revise loop vs the flow: {loop_over_chain:.1f}x per unit of run (band "
          f"1.3-2.2), {loop_over_chain_total:.2f}x over the whole panel (cap "
          f"{LOOP_INK_MAX}): {25.4 * back_run:.0f} + {25.4 * fwd_run:.0f} mm of lane "
          f"against the dialogue line, the dispatch, the two report files, the three "
          f"drops, the return lane and the leg into the user")
    print(f"  box edges: hub {LW_EDGE} pt at grey {grey8(ORC_INK)} runs "
          f"{edge_run['hub']:.0f}, chip {CHIP_EDGE_LW} pt at grey "
          f"{grey8(EDGE[CHIP[0]])} runs {edge_run['chip']:.0f}; hub/chip "
          f"{edge_ratio:.2f} (cap {EDGE_WEIGHT_MAX})")
    print(f"  the row is a SEQUENCE, not a fan-out: ONE dispatch out of the hub at "
          f"{25.4 * spans[0][0]:.1f}-{25.4 * spans[0][1]:.1f} mm with the panel's one "
          f"filled head, then the two report FILES of §4.3 at "
          + ", ".join(f"{25.4 * a:.1f}-{25.4 * b:.1f}" for a, b in spans[1:])
          + f" mm; numerals 1/2/3 at {NAME_PT} pt on page white at {num_ratio:.2f}:1 "
          f"(floor {GLYPH_CONTRAST}), each centred on its own arrow to "
          f"{25.4 * max(num_off):.2f} mm and standing {25.4 * num_clear:.2f} mm over it "
          f"(floor {25.4 * NUM_CLEAR:.2f}), over no chip {[round(v, 2) for v in num_over]}")
    print(f"  arrowhead outer width {({k: round(v, 2) for k, v in head_w.items()})} mm, "
          f"{({k: round(v, 2) for k, v in head_ratio.items()})}x the dispatch head "
          f"(cap {HEAD_RATIO_MAX}); one mutation scale {HEAD_SCALE:.2f} and one "
          f"{ARROW_LW} pt head stroke for every family; the open head is "
          f"{OPEN_HEAD_W} x {OPEN_HEAD_L} against round 13's 0.34 x 0.38")
    print(f"  two human gates, both standing ON the dialogue line and OUTSIDE the "
          f"container: clarify {25.4 * gate_span['ask'][0]:.1f}-"
          f"{25.4 * gate_span['ask'][1]:.1f} mm, plan confirmation "
          f"{25.4 * gate_span['plan'][0]:.1f}-{25.4 * gate_span['plan'][1]:.1f} mm, in "
          f"the {25.4 * user_right:.1f}-{25.4 * FRAME_X:.1f} mm between the user's ink "
          f"and the border; {25.4 * gate_gap:.2f} mm between them (floor "
          f"{25.4 * GATE_SEP:.2f}); tails land at y {ask_tip:.3f} in")
    print("  revise dash, measured on BOTH lanes: " + ", ".join(
        f"{k} {v['on']:.2f} pt on, {v['period']:.2f} pt period over {v['n']} marks"
        for k, v in dashes.items())
        + f", against LOOP_DASH {LOOP_DASH} ({100 * dash_err:.0f}% off, cap "
          f"{100 * LOOP_DASH_TOL:.0f}%); the two agree to "
          f"{max(lane_period) - min(lane_period):.2f} pt")
    print(f"  hub border prints {hub_edge['hub bottom']:.0f} on the edge the report card "
          f"shares, {hub_edge['hub left']:.0f} on the edge nothing shares")
    print(f"  left edge: letter ink {25.4 * left_ink['letter']:.2f} mm, content ink "
          f"{25.4 * left_ink['content']:.2f} mm, against " + ", ".join(
              f"panel {k} " + ("not rendered" if v is None else
                               f"{v['letter']:.2f} / {v['content']:.2f}")
              for k, v in siblings.items()) + " (read off their current renders)")
    print("  open arrowhead white: " + ", ".join(
        f"{k} widest {25.4 * v['widest']:.2f} mm, over the "
        f"{25.4 * HEAD_SLIVER:.2f} mm floor for {25.4 * v['open_len']:.2f} mm of "
        f"{25.4 * v['rows'] / MEASURE_DPI:.2f} mm of head"
        for k, v in heads.items()))
    print(f"  TWO revise lanes, which is what §4.4 draws: in, comp {BOX_CX[2]:.3f} -> "
          f"hub {REDELEG_X:.3f} on y {LOOP_Y:.3f} ('{loop_lab.get_text()}', dashed); out, "
          f"hub {RESTART_X:.3f} -> AI/ML {rerun_end[0]:.3f} on y {RERUN_Y:.3f} "
          f"('{fwd_lab.get_text()}', dashed). They run {25.4 * (RERUN_Y - LOOP_Y):.2f} mm "
          f"apart (band {25.4 * LOOP_SEP:.2f}-{25.4 * LOOP_SEP_MAX:.2f}), turn around "
          f"{25.4 * hairpin:.2f} mm apart on the hub's edge (band "
          f"{25.4 * HAIRPIN[0]:.2f}-{25.4 * HAIRPIN[1]:.2f}) and drop "
          f"{25.4 * (ROW_TOP - RERUN_Y - GAP_ARROW):.2f} mm onto their chips (floor "
          f"{25.4 * LANE_DROP_MIN:.2f}); the loop re-fires roles "
          f"{LANE_CHIPS['fwd']} and reaches the Biologist with no mark at all. The "
          f"outbound lane carries a {foot_mm:.2f} mm tail dot on the hub's edge against "
          f"a {head_w['open (dialogue, revise, report)']:.2f} mm head at the other end, "
          f"so the direction a reviewer read backwards is marked at BOTH ends")
    for k, lab in (("back", loop_lab), ("fwd", fwd_lab)):
        b = lane_boxes[k]
        print(f"  '{lab.get_text()}' ink {25.4 * b[0]:.1f}-{25.4 * b[2]:.1f} mm, over "
              + ", ".join(f"{CHIP[j]} {lane_over[k][j]:.2f}" for j in range(3))
              + (f", over the hub {lab_hub:.2f}" if k == "fwd" else "")
              + f" (cap {LAB_OVER_MAX} on {LANE_CHIPS[k]}, {LAB_FOREIGN_MAX} on the "
                f"Biologist)")
    print(f"  vertical rhythm: " + ", ".join(
        f"{k} {25.4 * v:.2f} mm" for k, (v, _) in v_gaps.items())
        + f"; lane to lane {25.4 * (RERUN_Y - LOOP_Y):.2f} mm, border to panel edge "
          f"{25.4 * (H - FRAME_BOT):.2f} mm")
    print(f"  NO report card. Three reports rise INTO the hub at "
          f"{25.4 * RET_IN_X:.1f} mm and one leaves it at {25.4 * RET_OUT_X:.1f} mm, "
          f"{25.4 * (RET_IN_X - RET_OUT_X):.2f} mm of bare lane between the two feet; "
          f"'{rep_lab.get_text()}' ink {25.4 * rep_box[0]:.1f}-{25.4 * rep_box[2]:.1f} "
          f"mm, {rep_hub:.2f} over the hub, over the chips "
          f"{[round(v, 2) for v in rep_over]}, clear of the container's border at "
          f"{25.4 * FRAME_X:.1f} mm and {25.4 * (FRAME_BOT - rep_box[3]):.2f} mm off the "
          f"bottom one (floor {25.4 * TYPE_CLEAR:.2f}). Round 15's card was "
          f"{25.4 * 0.252:.2f} mm deep for three words")
    print(f"  return arrow stops at y {ret_tip:.3f} in on x {user_cx:.3f} in with "
          f"{area['return target']:.3f} mm2 of ink in the 0.6 mm above it "
          f"(user ink bottom {user_bot:.3f} in)")
    print(f"  the user stencil is labelled '{user_tag.get_text()}', "
          f"{25.4 * tag_gap:.2f} mm over its own ink (floor "
          f"{25.4 * USER_LAB_GAP:.2f} mm); it prints grey "
          f"{grey8(STRUCT['muted'])} against the hub's {grey8(ORC_INK)}")
    print(f"  the dialogue line starts {25.4 * GAP_ARROW:.2f} mm off the user's ink at "
          f"x {user_right:.3f} in and ends the same off the hub at {ORC_X:.3f} in, in its "
          f"own grey {grey8(DIALOGUE_INK)} with an open head at BOTH ends: it prints "
          + ", ".join(f"{k} {25.4 * v:.2f} mm tall" for k, v in dlg_h.items())
          + f" against a bare line's {25.4 * ARROW_LW / 72:.2f} mm. The user's mouth "
            f"stands {25.4 * mouth_off:.2f} mm off its row (floor 0.61)")
    print(f"  chip {25.4 * BOX_W:.1f} x {25.4 * ROW_H:.2f} mm, derived as "
          f"2 x ({25.4 * CHIP_PAD:.2f} mm pad + {25.4 * GLYPH_INK_HALF:.2f} mm half a "
          f"glyph) against round 15's 9.76 mm; widest name {25.4 * lab_w:.1f} mm; "
          f"gap {25.4 * GAP:.2f} mm")
    print(f"  the inbound lane's label is set into its own lane, {25.4 * to_frame:.2f} mm "
          f"under the frame and {25.4 * (RERUN_Y - lane_boxes['back'][3]):.2f} mm over the "
          f"outbound one; the two labels clear each other by "
          f"{-25.4 * lab_x_overlap:.1f} mm in x")
    for k, v in paths.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
