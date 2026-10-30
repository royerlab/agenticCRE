"""Figure 2 panel c -- pass rate per rubric item, with the coverage that produced it.

What the panel argues
---------------------
Three rubric items carry a whole 95% interval below the overall rate's OWN 95% interval,
and all three apply only sometimes. VER-1 is the near miss and the panel draws it as one:
its interval ends inside the reference band. Panel b carries the agreement statistic that
says whether a low row measures the agent or measures the rubric.

Round 14 rebuild, against the round-13 review
---------------------------------------------
* THE DOT AREA SAID PRECISION AND THE DATA SAID THE OPPOSITE (review 1). Round 13 drew
  "dot area = marks" and the review measured what a positive mapping leaves standing: the
  panel borrows the forest plot's form, area means precision there, and on the two rows the
  title is about the two run opposite -- BIO-5 draws 1.77x the area of BIO-6 on the wider
  interval. The drawn string now DENIES the convention, "dot area = marks, not precision".
  It is 29.2 mm, against 16.7 mm of head line free right of the band's upper bound, and
  neither bound may leave its own band edge to make room. It therefore sits on the TITLE's
  baseline, right-aligned at the margin: 44.1 mm of free paper after the title's last
  glyph, 15.1 mm of white between the two, 6 pt chrome grey under an 8 pt near-black title,
  and standing over the twelve upper dots at 136.5 to 165.7 mm. Review 1's own first fix --
  ONE diameter for every dot -- is not taken, because the author's brief for this round
  keeps the coverage encoding; the cost it measured stands and is reported below.
* THE PANEL IS 62.0 mm TALL AND THE BRIEF SAYS 53.3 (review 2). Nothing in the panel can
  close that: see "Why the height has a floor". `PLACED_H_MM` is the panel's own built
  height, `check_placed_height` recomputes the floor from the rendered type, and
  `assemble.py` stacks panels at their natural height and computes the page as a sum, so
  the placed PDF is not scaled. What is left is the author's: Figure 2's page budget has to
  carry 62.0 mm for panel c, or rows move to the SI.
* THE HEAD LINE ENDED IN THREE NUMBERS THAT READ AS A SEQUENCE (review 3). 0.854 in the
  sentence, then the band's two bounds, with 5.6 mm in front of the pair against 3.3 mm
  inside it -- a ratio of 1.7, too small to bind the pair. The two bounds carry their value
  by POSITION and 0.854 does not, so a reader who takes the positional rule from the pair
  reads 0.854 off the scale below it, where it falls at 0.746 to 0.777. GAP_HEAD rises from
  5.3 to 7.2 mm; the ratio is 2.5 and the sentence still starts 4.0 mm clear of the marks
  head. The dot-area key's departure also means the line now ENDS on the pair, which
  `check_head_anchors` asserts.
* THE ROW TINT COULD NOT SURVIVE A LIGHT PRESS RUN (review 4). It rendered at level 240, a
  5.9% step, and it is the only ink holding a row across the 66 mm between that row's own
  cells; six of the twelve upper rows are bare paper between two tinted ones. It is level
  235 now, a 7.8% step, and still 23 levels lighter than the band at 212, so the band stays
  a separate object where the two overlap. The void itself is not closed and cannot be at
  this width: see "Why the void survives".
* THE LOWEST CAP SAT ON THE LEFT END OF THE RULE (review 5). Round 13 drew the rule from
  XTICKS[0] = 0.40 to keep it between labelled positions, which left 0.42 mm between the
  rule's terminus and BIO-5's lower cap: at 170 mm the bottom interval appears to run off
  the end of the scale, which is the look of a CLIPPED bar. Nothing is clipped -- 0.4034
  against a scale reaching 0.38. The rule is drawn from X_LO, 0.40 stays the first label,
  and 3.6 mm of visible rule now sits left of the cap.
* THE RULE WAS THE FAINTEST LINE AND ITS TICKS AMONG THE DARKEST MARKS (review 6).
  `tick_params(colors=NUM_INK)` sets the tick MARKS as well as the labels, so four marks at
  72% ink hung off a rule at 25%. The marks take SPINE_INK with the rule; only the digits
  are a value a reader reads. `check_rule` asserts both the bounds and the shared ink.
* THE WHITE UNDERLAY ON BIO-2 ONLY THINNED THE REFERENCE (review 8). It rendered as two
  1 px white slivers, 0.085 mm each, which cannot separate a 0.25 mm cap from a 0.32 mm
  line 0.17 mm away; what it did do was cut the dashed reference to half thickness over the
  cap's height, so the one visible effect was a dropped dash in the line the title is
  checked against. It is gone. The cap prints in its own ink and the legend carries 0.8551
  against 0.8541.
* "marks" PRINTED TWICE ON ONE BASELINE (review 7). The two uses are on two baselines now,
  and they name ONE field: the column prints the count and the dot area draws it, which is
  the relation review 7 accepts for the two uses of "34 traces". The denial costs two words
  against the four review 7 wanted removed, so the panel's chrome is 51 words, not 45.

Round 13 rebuild, against the round-12 review
---------------------------------------------
* SIX DAGGERS WERE DRAWN AND KEYED NOWHERE (review 1, blocker). The only drawn string that
  touched the property was the title's "all three apply only sometimes", which names THREE,
  so a reader who counted the marks met six against a three. A dagger is also a footnote
  call, and the foot of the panel held an interval key and an axis name and no footnote.
  Round 12's justification was that "panel b sets the same dagger against the same
  property": panel b sets an ASTERISK and asserts that no dagger is set there, and panel b's
  own comments assume THIS panel carries the key, so both panels believed the other one
  keyed it. The mark is keyed at the foot now, on the tick labels' baseline, under the
  column the six daggers sit in, and the key carries the COUNT, which is the number the
  title's "three" collides with. The glyph split across Figure 2 is unchanged and now true:
  panel c owns the dagger, panel b owns the asterisk.
* THE DAGGER PRINTED AT HALF THE WEIGHT OF ITS OWN CODE (review 1). At 6 pt it laid 88 ink
  pixels at a median of 188/255 against 398 at a median of 107 for the "BIO-3" beside it.
  It is set at GATE_PT, and `check_gate_ink` rasterises every dagger and its own code and
  fails if the median gap reopens.
* THE DOT-AREA KEY WAS PARKED OVER THE ITEM-LABEL COLUMN (review 2). 28.9 mm of 6 pt grey
  starting at 13.0 mm, over labels running 18.7 to 46.5 mm, 51 mm from the nearest dot it
  governed. Round 13 moved it to the right margin on the head line, over the dots, and
  dropped the denial to fit the width; round 14 keeps the position over the dots, restores
  the denial, and buys the width from the title's baseline. Review 2's own fix -- one
  diameter for every dot -- is NOT taken: the author's brief keeps the coverage encoding.
  The cost the review measured stands and is reported below under "What the dot size can
  and cannot resolve".
* THE ROW TINT ENDED ON THE AXIS MAXIMUM (review 3). The stripe's right edge at 165.61 mm
  was the only vertical edge in the plot region that coincided with the rule's end at
  165.69, and on BIO-5 -- the row the title is about -- a 2.96 mm grey rectangle ran 44.8 mm
  past that row's own cap and stopped on 1.00. The plot box now stops TINT_OVERRUN short of
  the right margin while the stripe still runs to it, so the stripe overruns the scale at
  BOTH ends and cannot terminate on a value. Round 13 also pulled the rule back to its
  first labelled tick, which round 14 undid: see review 5 above.
* FOUR MARKS PRINTED ON REFERENCE FEATURES (review 4). Nothing in the data can move. Round
  13 drew a white underlay under BIO-2's caps; round 14 dropped it, for the reason under
  review 8 above. All four are stated as numbers for the SI table.
* EVERY NUMBER THAT WAS NOT A ROW LABEL PRINTED IN THE CHROME INK (review 5). The counts
  column the design spec calls mandatory and the four tick labels a reader reads a rate off
  were 32 levels lighter than the words on their own baselines. The split is by USE now:
  NUM_INK for anything a reader reads a value from, CHROME_INK for apparatus.
* THE HEAD LINE RANKED ITS BLOCKS BY THE WIDTH OF THE GAPS (review 6). Five blocks in one
  size and one grey with gaps of 5.84, 5.59, 12.02 and 3.90 mm. Nothing is sequenced now:
  the marks head sits on its column's right edge, the reference's sentence is right-aligned
  GAP_HEAD before the lower bound, the two bounds sit on the band's edges, the dot-area key
  sits on the right margin, and `check_head_anchors` asserts each registration instead of
  asserting that the gaps match. The axis name is set in NUM_INK so it outranks the key
  beside it, and the marks head says "5 human reviewers", because the SI figure sets these
  five against ten simulated personas.
* THE PLACED HEIGHT IS DECIDED (review 7). PLACED_H_MM is 62.0 mm, the panel's own built
  height. 53 mm is unreachable at this type floor and the only route to it deletes the six
  conditional rows the title's claim is about. Figure 2's page budget carries 62.0 mm.
* THE VOID (review 8) is measured and reported, and the stacked layout stands. See "Why the
  void survives".

Round 12 rebuild, against the round-11 review
---------------------------------------------
* ROW TRACKING FAILED INSIDE THE PLOT BOX (review 1, blocker). The leader stopped 1.4 mm
  left of the box and the first mark on the row sat up to 91.6 mm further right, so twelve
  of fifteen rows carried 62.4 to 91.6 mm of bare paper at a 2.95 mm pitch. The row is now
  carried by an ALTERNATE-ROW TINT, a 5.1% step from paper, one pitch tall, running the
  full width from 7.7 mm to the right margin and passing UNDER the reference band. A tint
  is an area, not a horizontal line, so it cannot be read as an interval, which is what
  round 10's leader was. An untinted row is a white stripe between two tinted ones, so
  every row is held by continuous ink along its whole length. `check_row_tracking` asserts
  the alternation and the span; `check_bare_runs` now measures from the label to the ROW'S
  OWN LOWER CAP rather than to the plot box, which is the edge the panel never draws.
* BOTH LEADERS ARE GONE (reviews 1 and 2, blockers). The second segment ended on an
  invisible edge in the spine's own ink, so each row read as "167 ........" pointing at
  blank paper. The first segment crossed 3 to 15 mm between a label and its count, which
  the tint now carries, and R7 says a mark that loses nothing when erased is erased.
* A DASH TUPLE IS SCALED BY THE LINE WIDTH (review 3). `lines.scale_dashes` multiplies the
  pattern by the width, so REF_DASH = (3.0, 1.4) at 0.9 pt printed 2.88 pt on and 0.96 pt
  off, not the 3.0 and 1.4 the code claimed, and round 11's "five dash periods" was
  computed from the unscaled numbers. The pattern is DECLARED in printed points as
  REF_DASH_PT and divided by the width before it is passed. `check_dash_render`
  rasterises the line and measures what the renderer laid down.
* DOT AREA STILL READ AS A FOREST PLOT'S WEIGHT (review 4). The correction was one word in
  the legend. It is now the first block of the head line, "dot area = marks, not
  precision", 5.3 mm before the marks column's own head, so the reader meets it with the
  column whose digits the dot area draws. The author's brief for this round keeps the size
  channel, so review 4's other option -- one diameter -- is not taken. There is no head-line
  space directly over the dots: the twelve upper dots span 132.8 to 158.7 mm, where the
  band's two bounds are set, and the three low dots span 93.5 to 106.6 mm, where the
  reference's sentence is. The report states this.
* THE KEY LINE READ AS FOUR INTERCHANGEABLE PHRASES (review 5). The size key moved to the
  head line and the dagger key to the legend, so the line now carries the interval specimen
  at the left margin and the axis name centred on its own box, with nothing between them.
  No key word enters the plot's horizontal span; `check_keys_clear_plot` measures the TEXT
  boxes as well as the specimen marks.
* THE BREAK IN THE DASHED REFERENCE ENCODED NOTHING A READER CAN DECODE (review 7). One
  1.52 mm gap in a line whose own gaps are 0.42 mm read as a missing dash, and BIO-2's cap
  abutted it. The break is gone. The interval draws ABOVE the reference, so a cap prints
  over the line, and the three coincident values are stated in the legend.
* THE MARKS HEAD OPENED OVER THE LABEL COLUMN (review 8). It started 5.1 mm left of where
  the longest label ends. The part set on the column is "marks" alone, 5.5 mm wide, and the
  rest runs right, so the head starts 1.0 mm clear of the labels. `over` is asserted
  positive instead of being allowed 7 mm of reach-back.
* THE DAGGER SAT IN A SHARED COLUMN (review 8). It left 2.0 mm after a BIO code and 1.1 mm
  after a wider DEC code, so "BIO-7  †" read as a detached mark. Each dagger is now set
  GAP_DAG after its OWN code and the six run ragged, which costs nothing because the column
  carries no head.
* THE PLACED HEIGHT (review 6) is NOT resolved here, because it is not this script's to
  resolve. `PLACED_H_MM` states the slot and the build computes the floor: fifteen 6 pt rows
  at the pitch that still leaves 1.2 pt of white between labels, plus the chrome, come to
  56.9 mm, so the brief's 53 mm is unreachable at this panel's own type floor. Setting
  `PLACED_H_MM` below the floor fails the build rather than silently scaling 6 pt to 5.2 pt.

Round 11 rebuild, against the round-10 review
---------------------------------------------
* THE LEADER AND THE INTERVAL WERE ONE LINE (review 1, blocker). The second leader segment
  ran to the row's own lower cap, so it was a horizontal line on the row's baseline, which
  is the glyph the panel uses for an interval, and it stopped 0.59 to 1.27 mm short against
  its own 0.59 mm dot gap. Seven leaders crossed the reference band and five crossed the
  dashed line, so BIO-3's row drew one extent from 54.5 to 162.9 mm across the reference.
  Every leader now stops on ONE vertical, 1.4 mm left of the plot box, and no leader enters
  the data span, the band or the dashed line. The nearest cap to any leader end is BIO-5's,
  5.1 mm away, which is five dash periods.
* THE REFERENCE HEAD POINTED ITS DIGITS AT THE WRONG MARKS (review 2). One right-aligned
  string put "0.854" 0.3 mm from the dashed line, which teaches reading the head by
  position, and then put "0.827" and "0.879" 17.1 mm right of the edges they name, over
  dots at a pass rate near 0.93. The head is three objects now: the sentence sits in the
  empty left half of the head line and ends 3 mm clear, "0.827" ends ON the band's left
  edge and "0.879" starts ON its right edge. `check_ref_heads` measures each bound's near
  edge against its own band edge and fails above 0.5 mm.
* THE SIZE KEY DENIED WHAT ITS OWN GLYPHS SAID (review 3). Two specimen dots and the words
  "marks judged, not precision" sat 55 mm from the nearest dot they governed. The specimens
  are gone, because the count is printed on every row and calibrates better than a specimen
  can, and the key is one positive clause, "dot area = marks judged", at the right end of
  the key line, 40 mm from the nearest dot. The forest-plot denial moves to the legend.
  D_MAX falls from 5.6 to 5.0 pt, so the largest dot is 1.76 mm rather than 1.98 mm and
  carries less of the weight a forest plot's square would. Review 3 asked for ONE diameter;
  the author's brief for this round keeps dot size by judged-n, and the design spec calls
  it mandatory, so the encoding stays and the report states the conflict.
* THE LEADER ENDS FORMED A STAIRCASE AGAINST THE SORT (review 4). They tracked each row's
  lower bound, so the edge carried a value and stepped backwards twice in a sorted table.
  One vertical now, carrying nothing.
* THE COLUMN HEAD DID NOT RELATE ITS TWO SAMPLE SIZES (review 6). It reads "marks of 170
  (34 traces x 5 reviewers)", set so that "marks of 170" still ends on the column's right
  edge and the parenthetical runs right into the empty half of the head line.
* FOUR MARKS LANDED ON THE REFERENCE (review 7). BIO-2's lower cap is 0.0011 above the
  overall rate, 0.18 mm at this scale. The dashed line carries a 1.0 mm white break at any
  row whose cap or dot falls within 0.5 mm of it, so the two marks stay separable, and the
  legend states the three coincident values.
* THE FOOT CARRIED THREE STACKED GREY LINES (review 8). The axis name moves onto the key
  baseline, which removes the `xname` band: the panel is 2.43 in (61.7 mm) rather than
  2.55 in (64.9 mm). The brief's 53 mm is not reachable; see "Why the height has a floor".
* THE EMPTY LEFT HALF OF THE PLOT BOX (review 5) is not closed, and the leaders no longer
  cross it. See "Why the void survives".

Round 10 rebuild, against the round-9 review
--------------------------------------------
* THE DOT SIZE READ AS A FOREST PLOT'S WEIGHT (review 1, blocker). Dot area is linear in
  marks judged, but the panel borrows the forest-plot form, where area means precision, and
  in these data the two run opposite: BIO-5 carries the widest interval in the panel on 113
  marks while BIO-6 carries a narrower one on 64. The channel is now NAMED where the
  specimens are: the size key reads "marks judged, not precision". The review offered a
  two-step glyph instead; it is not taken, because the six items under 120 marks are exactly
  the six conditional ones, so a two-step dot would redraw the dagger column and encode
  nothing new (R7).
* ROW TRACKING FAILED OVER 23 mm OF BARE PAPER (review 2, blocker). A row crossed up to
  23 mm from a label to a number and up to 72 mm from a number to its dot, with no leader,
  rule or tint, at a 2.96 mm pitch. Every row now carries a DOTTED LEADER from the marks
  column to its own lower cap, which is the Cleveland dot plot's own device, and the two
  inner gutters drop to about 3 mm. `check_bare_runs` measures the longest run of bare
  paper along every row and fails above 8 mm, so the guard measures the defect rather than
  a width.
* THE PASS-RATE COLUMN PRINTED THREE DECIMALS NO INTERVAL SUPPORTS (review 5). The
  narrowest interval in the panel is +/- 0.028 and the column claimed +/- 0.0005, while
  restating a position the plot draws to scale. The column and its two gutters are gone.
  The marks column stays: the design spec calls judged-n mandatory.
* THE HEAD READ AS THREE MISALIGNED LINES (review 3). The band's two bounds sat one row
  pitch above row 1 in the row numbers' own size and ink, the column heads sat on a third
  baseline, and the dashed reference poked 0.7 mm up between the two bounds. There is ONE
  head baseline now. The bounds moved into the reference's own head, in the order the band
  draws them, and the head is right-aligned at the margin and asserted to span the band it
  names. Nothing rises above the band, so nothing pokes.
* THE TITLE RESTED ON INK A PRESS CAN DROP (review 6). The band was a 10% step from paper
  and the dashed reference a 20% step from the band at 0.6 pt. The band is `GREY["band"]`,
  a 17% step; the reference is `STRUCT["muted"]` at 0.9 pt with a longer dash, a 37% step
  from the band. `check_ink` asserts both steps as numbers. LOW_CI was a 9% step from
  PLAIN_CI, a second encoding of the title's binary that no press holds; the three low
  rows' intervals now carry the dot's own ink, a 42% step.
* THE AXIS NAME DID THE LEGEND'S WORK (review 8). It is "judged pass rate"; the denominator
  is stated once in the legend, as the design spec asks.
* THE PLOT'S EMPTY LEFT HALF (review 4) is arithmetic at this width and is NOT closed. See
  "Why the void survives" below.

Round 9 rebuild, against the round-8 review
-------------------------------------------
* THE GUTTER HEAD INVERTED THE TITLE (review 1, blocker). "applies only sometimes" was set
  at x_code, so it shared a left edge with BIO-3 and with every code under it, while its
  specimen tick sat 4.1 mm away on the x of the six data ticks. Read as a table it said all
  fifteen items apply only sometimes; the title says three do. The head is gone. The six
  conditional items now carry a DAGGER beside the code, which is the mark panel b already
  uses for the same property, and the dagger is named on the bottom key line where the
  other two chrome explanations live. `check_heads_over_own_column` measures every drawn
  head against every column anchor and fails if one starts on a column it does not head.
* HALF THE TITLE WAS 88 TO 155 mm FROM THE DOTS IT QUALIFIED (review 2). The conditional
  mark sat in a left gutter and the dots it flags start at 92 mm, so the reader carried a
  flag across the panel at a 2.95 mm row pitch with no leader. Worse, three adjacent ticks
  printed as a 7.8 mm dashed left rule, i.e. as chrome. The dagger removes the carry
  entirely: it sits 0.6 mm from the code it belongs to, and the reader reads code, dagger,
  label, number, dot in one left-to-right sweep. Round 8's review offered a moved gutter
  as an alternative; the dagger fixes the blocker and this finding with one mark instead
  of two, and it ends the figure drawing one property two ways across two panels.
* THE REFERENCE WAS POOLED FROM THE ROWS AND THE PICTURE CALLED IT EXTERNAL (review 3).
  `main` computes it as sum(yes)/sum(n) over the fifteen items and asserts it against the
  stored value, so the band is a mark-weighted mean of the plotted rows. The head now says
  so: "overall, pooled over the 15 items: 0.854". Its interval left the parenthetical,
  where "0.879" printed 1 mm from the band edge that means 0.827, and the two bounds are
  now set AT their own edges, 0.827 outside the left edge and 0.879 outside the right.
* THE TWO COVERAGE CHANNELS ENCODED 5x THE INDEPENDENT SAMPLE SIZE (review 4). The column
  printed 64-168 and dot area is linear in the same count, while the bootstrap resamples 34
  traces. The ceiling was stated once, on a key 73 mm diagonally from the column. The
  column head now reads "marks of 170" -- panel b's own head for the same quantity -- and
  the bottom key no longer carries it. `check_ceiling_once` asserts 170 is drawn once and
  within 0.6 in of the column it describes.
* THE INTERVAL KEY CARRIED A DECOY SIZE SPECIMEN (review 5). Its centre dot was 1.19 mm
  against a 1.27 mm "64" specimen 24 mm away on the same line, so the key line read as
  three size steps of which one had no number. The interval key is a capped segment now.
* THE PLOT SPENT 53 mm ON A VOID (review 6). Twelve of fifteen rows live above 0.75 and the
  axis runs from 0.38 to hold three outliers. The plot box drops from 89.6 mm to about
  75 mm and the width goes to the table's gutters. The void is structural, not removable:
  it is the axis range the three low intervals need, and at the new scale it still costs
  about 15% of the panel. The axis is still not broken, for the reason below.
* THE INTERVAL COLUMN REDREW THE PLOT IN DIGITS (review 7). Fifteen rows of
  "0.958 (0.928-0.982)" spanned 17.5 mm to restate marks already drawn to scale. The
  column keeps the point estimate and loses the parenthetical; the bounds are in the SI
  table. The justification for printing them died when the band was drawn, because VER-1's
  upper cap now visibly ends inside it.
* THE HEAD READ AS A SIXTEENTH ROW (review 8). It cleared the first row by 3.54 mm against
  a 2.95 mm pitch and carried a tick identical to the six below it. `head_gap` rises to
  0.055 in and `check_head_separation` asserts the baseline gap exceeds 1.4 x PITCH.

Round 8 rebuild, against the round-7 review
-------------------------------------------
* THE TITLE RESTED ON A GAP NOBODY CAN SEE (review 1, blocker). It claimed VER-1's interval
  fell "wholly below the overall rate". True against the point estimate, by 0.0064, which
  printed as 1.19 mm, while the three other named items cleared the line by 17 to 24 mm. The
  reference is now drawn as what it is: `stats.json` stores a 95% interval for the overall
  rate, 0.827 to 0.879, and the panel draws it as a band with the point estimate dashed
  inside it. Against that band exactly three items fall wholly below, all three conditional,
  and VER-1's upper cap lands INSIDE the band where a reader can see it. The title names the
  three. `check` asserts the set from the stored bounds and asserts VER-1 is not in it.
* THE NUMBERS ARE BACK, AND THEY FILL THE VOID (reviews 2 and 3). A conventional forest-plot
  column, "pass rate (95% CI)" and "marks", sits between the labels and the plot. It prints
  VER-1's 0.848 against the head's "overall 0.854 (0.827-0.879)", so the blocker's 1.2 mm
  visual judgement is now a printed comparison; it restores the judged-n the design spec
  calls mandatory (spec, Panel c, lines 97-99); and it fills the 72.6 x 29.4 mm hole the
  review measured in the centre-left. Dot area stays as the redundant channel.
* THE SIZE KEY LEFT THE PLOT (review 5). Its two specimen dots sat at pass rate 0.384 and
  0.413 on the scale below them, in the data's own ink and shape. The key and the interval
  key are now on the bottom line, left of the plot box entirely; `check_keys_clear_plot`
  asserts the right edge against x_plot, not against the leftmost cap.
* THE AXIS NAME IS A NAME AGAIN (review 7). It read "judged pass rate = yes / (yes + no);
  95% CI resamples the 34 traces, reviewers fixed", 16 words, the second clause identical
  for all fifteen rows. The resampled axis is now a two-mark key -- a specimen interval and
  "95% CI resamples the 34 traces" -- and the full sentence is in the legend.
  `check_drawn_axis_name` asserts that exactly ONE drawn string names the resampled axis.
* THE TICK LABELS NO LONGER TOUCH THE AXIS NAME (review 4). They cleared by 0.17 mm. The
  `axis` band grew and `check_axis_name_clearance` now MEASURES the rendered gap between the
  tick labels and the axis name instead of trusting the band heights.
* THE NESTED TICK IS GONE (review 6; the tick itself went in round 9). BIO-6's gutter
  tick was indented 0.68 mm to say it is
  judged on BIO-5's yes marks. Nobody reads a 0.68 mm indent of a 0.51 mm mark at print
  size, and the design spec gives the BIO-5 to BIO-6 connector to panel b (spec line 75).
  All six ticks are on one line and the dependency is one clause in the legend.
* ONE LEFT EDGE FOR THE TITLE AND THE ROWS (review 8). The title and the fifteen codes
  share x_code and the panel letter sits outside it. Round 8 also set the gutter head on
  that edge, which round 9's blocker undid. PITCH rose from 0.106 to 0.116 in, and `check_row_spacing` measures the
  rendered gap between adjacent label boxes rather than assuming the pitch is enough.

Why the void survives
---------------------
Twelve of the fifteen rows live above 0.75 and the axis has to reach 0.38 to hold the three
that do not, so the region left of 0.75 is empty for twelve rows. Call the table's right
edge x_n and the plot's declared width w. With the plot's right edge TINT_OVERRUN inside
the margin, the bare width between the table and the first mark of the top twelve rows is

    165.6 mm - 8.0 mm - x_n - 0.403 * w

so it shrinks only by pushing x_n right (wide gutters, which review 2 calls a blocker) or
by widening w past what the page has. Deleting the pass-rate column, which review 5 asks
for, moves x_n LEFT and makes the number bigger. At 170 mm the two reviews cannot both be
satisfied by moving columns: about 50 mm of this panel is empty by arithmetic.

Round 10 crossed the empty region with a leader per row and round 10's review showed the
cost: a leader is a horizontal line on the row's own baseline, which is the interval's own
glyph, so seven rows drew one extent across the band. Round 11 stopped the leader at the
plot box, and round 11's review showed the cost of that: the leader ended on an edge the
panel never draws, and the twelve upper rows still crossed 62 to 92 mm of bare paper with
nothing to hold the line.

The empty region is still not closed -- it is arithmetic at this width -- but it is no
longer bare. An alternate-row tint runs the full width under every other row, so the reader
tracks a row by the stripe it sits in or by the two stripes it sits between. A tint is an
area and cannot be mistaken for the interval it passes under, which is what disqualified
the leader twice.

Two panel-level cures exist and neither is taken. A broken axis is impossible: DEC-1's upper
cap 0.765 sits above VER-1's lower cap 0.750, so a break anywhere in the gap cuts two
intervals, and `check` asserts the overlap. A separate stub box at its own 0.38 to 0.80
scale would hold the three low rows, but that scale does not reach the band at 0.827 to
0.879, so the panel's own claim -- those three fall wholly below the band -- would no longer
be a thing a reader can see. The structural answer is review 5's first option: the panel
wants to be about 60 mm of plot box beside panel b.

THAT IS A FIGURE-LEVEL CHANGE AND IT IS NOT TAKEN. Figure 2 stacks three panels at 170 mm
and panel c is the third; setting c beside b re-cuts panel b as well, and panel b is not
this script's to re-cut. The measurement is in the build log so the next round can rule on
it rather than re-derive it: 56.8 mm of the 95.3 mm plot box, 60% of it, carries no mark
from any of the twelve upper rows. Narrowing w alone does not help, because the void is a
fixed FRACTION of w: the twelve upper rows start at 0.75 on a 0.38 to 1.00 scale, so 60% of
whatever width the box is given is empty for them, and the width taken off the box reappears
between the table and the box.

Why the height has a floor
--------------------------
The brief asks for about 53 mm. Fifteen rows of 6 pt labels need a pitch that leaves white
between a descender and the ascender below it; at PITCH = 0.116 in the measured white is
2.17 pt, and `check_row_spacing` fails under 1.2 pt. Squeeze the pitch until that guard is
exactly met and the rows are 38.8 mm; the title, the head line, its gap, the tick labels and
the key line add 17.8 mm, so the panel's FLOOR is 56.6 mm and the brief's 53 mm is not
reachable with fifteen 6 pt rows at any pitch. The panel is built at 62.0 mm, which buys
2.17 pt of white rather than 1.2.

Scaling a 62.0 mm file into a 53 mm slot sets every 6 pt string at 5.1 pt. That is above the
5 pt floor of R8 and below this panel's own 6 pt rule, which it applies to fifteen row
labels, fifteen counts and four tick labels. `PLACED_H_MM` carries the decision: leave it
None and the panel is placed at its natural height; set it below the computed floor and the
build fails rather than scaling the type silently. The two ways out are the author's: accept
62 mm in the figure, or move rows to the SI until the remainder fits the slot at 6 pt.

What the dot size can and cannot resolve
----------------------------------------
Dot area is linear in judged-n, which is the honest encoding for a count, and it separates
the six gated rows (1.23 to 1.57 mm of diameter) from the nine ungated ones (1.62 to
1.82 mm). Inside the ungated nine it resolves nothing a reader can use: n runs 132 to 168,
the diameters run 1.62 to 1.82 mm, and the largest step between adjacent ranks is 0.125 mm.
No reader resolves 0.125 mm of disc diameter on paper. That is why the count is PRINTED as
well; the column calibrates better than the channel beside it, and `check` asserts both
come from the same field.

FOUR consecutive reviews have asked for ONE diameter, on the ground that the separation the
channel does carry -- gated against ungated -- is already drawn by the dagger column and
given exactly by the printed counts, and that area in this glyph set means precision, which
these data invert. The author's brief for this round keeps the encoding, and the design spec
calls judged-n in dot size mandatory, so the encoding stays. What round 14 changes is that
the panel now DENIES the precision reading in its own ink rather than only in the legend.

The cost is written down here so the ruling is made on numbers. The channel's own range is
0.68 mm of diameter over a 2.6x span of n. Inside the nine ungated rows -- the panel's
ordinary case -- it is 0.20 mm, and the largest step between adjacent ranks is 0.131 mm,
which no reader resolves on paper. If the author rules for one diameter, the change is
D_MAX alone: `dot_diam` stops taking n, `SIZE_KEY` and its check come out, and the printed
count carries coverage by itself, exactly as it already does for the nine rows the channel
cannot separate.

Why the axis is NOT broken
--------------------------
No break point exists. Every value in 0.4034 to 0.7647 falls inside some drawn interval:
BIO-5 covers 0.4034 to 0.7255, DEC-1 covers 0.5109 to 0.7647, and VER-1 starts at 0.7500,
below DEC-1's top. The two clusters OVERLAP, so a break anywhere in that range cuts an
interval in half. `check` asserts the overlap, so if the numbers ever separate the build
says a break has become possible.

What is plotted, and what is not
--------------------------------
judged = yes / (yes + no), the only convention the reviewers were shown. The `brief`
convention (0.746 overall) is NOT drawn: it moves items unevenly -- BIO-4 falls 0.878 to
0.512 while BIO-1 moves 0.005 -- so putting the two on one axis would invite a comparison
the marks do not support. It belongs in the running text.

Every interval drawn is a stored one-axis bootstrap over the 34 traces with the reviewers
held fixed. A bootstrap crossing reviewers AND traces is about 1.73x wider; it has not been
independently re-derived, so it is not drawn, and the legend states both that fact and what
it would do to VER-1.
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.text as mtext

from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,
                     WONG, GREY, STRUCT, ACCENT, AGENT, FAMILY, OUTCOME, NAME,
                     BODY, SMALL, TINY, tidy)
from fig2data import (load_rubric_short, check_labels, human_items, load_stats, ITEMS,
                      CI_FOOTER, PASS_DEF, GATED, GATE_DEPENDENCY, GATING_CAVEAT)

apply()

OUT = os.path.join(_MFIGS, "figures/panel_fig2c")

#: Every row could carry one mark per reviewer per trace. `check` asserts it from the
#: marks rather than trusting the arithmetic, and the size key prints it.
TRACES, REVIEWERS = 34, 5
CEILING = TRACES * REVIEWERS

#: The mark for an item that applies only when the run did a particular thing. Figure 2
#: splits the two footnote families on purpose: panel c owns the single dagger and spends
#: it on this one property, panel b owns the asterisk and spends it on the note under its
#: own group head, and `panel_fig2b.check` asserts that no dagger is set there. Round 8
#: drew a tick in a left gutter here, and the gutter's head read as a column head over the
#: item names.
DAGGER = "†"
#: The dagger is SET LARGER THAN THE ROW. A dagger is a thin vertical stroke with one
#: crossbar; at 6 pt in a Light face the round-12 render laid 88 ink pixels at a median of
#: 188/255, against 398 pixels at a median of 107 for the "BIO-3" beside it, so the flag
#: printed at about half the weight of the code it flags and would be the first mark lost
#: on an uncoated press. At 7 pt the glyph keeps the row's cap height and gains stroke.
#: `check_gate_ink` rasterises both and fails if the dagger stops reaching the code's ink.
GATE_PT = 7

#: How much wider a bootstrap that resamples reviewers AND traces came out when it was
#: computed. It is NOT in stats.json and has not been independently re-derived, so nothing
#: is drawn from it; the legend states the factor and what it would do to VER-1, which is
#: the one row where the difference changes a claim.
CROSSED_FACTOR = 1.73

# --------------------------------------------------------------------------------------
# What belongs in the figure legend, not in the panel.
#
# The round-6 review measured the method sentence covering three rows of data in a panel
# whose brief was "too much text". It is not drawn. It is printed by the build so the
# legend can be set from the string the build itself checks.
#
# The panel now draws TWO kinds of interval -- fifteen per-item intervals at 2,000 resamples
# and the overall rate's interval at 4,000 -- so the footer names both counts. The design
# spec's own footer was written for a panel with one interval; its two load-bearing
# fragments are asserted verbatim below. `fig2data.CI_FOOTER` names AC1's 1,000 instead,
# because panel b draws an AC1 interval and this panel does not; the import stays so the
# difference stays checkable.
# --------------------------------------------------------------------------------------
CI_FOOTER_C = ("95% percentile bootstrap resampling the 34 traces, reviewers fixed; "
               "2,000 resamples for a per-item pass rate, 4,000 for the overall rate; "
               "seed 20261005")
LEGEND = f"{CI_FOOTER_C}. {PASS_DEF}."

#: The two fragments of the design spec's footer that may not be reworded.
SPEC_HEAD = "95% percentile bootstrap resampling the 34 traces, reviewers fixed"
SPEC_SEED = "seed 20261005"

#: Everything the panel no longer draws, for whoever writes the legend.
#: Marks the drawing cannot separate. SI-table material, deliberately kept OUT of
#: LEGEND_EXTRA: a caption that spends a paragraph on which dots overlap is describing the
#: rendering rather than the result.
SI_COINCIDENCES = (
    "Marks that land on a reference and that the drawing cannot separate: {coincide}."
)

LEGEND_EXTRA = (
    "The reference is the overall judged rate, {ov:.3f}. It is not an external benchmark: "
    "it is these fifteen rows pooled over their marks, sum(yes) / sum(n), so an item with "
    "few marks carries little weight in the line it is measured against. It is drawn as a "
    "dashed line inside its own 95% interval ({ov_lo:.3f} to {ov_hi:.3f}), which is the "
    "band; three items fall wholly below that band, clearing it by {sep_lo:.1f} to "
    "{sep_hi:.1f} of their own half-width. {near} is the near miss: its interval ends at "
    "{near_hi:.3f}, below the point estimate but inside the band. "
    f"Every interval is a percentile bootstrap over the {TRACES} traces with the "
    f"{REVIEWERS} reviewers held fixed; it does NOT resample the marks, so the independent "
    f"sample size behind an interval is {TRACES}, not the 64 to 168 marks the column "
    "prints. A bootstrap "
    f"crossing reviewers and traces came out about {CROSSED_FACTOR:.1f}x wider and has not "
    "been independently re-derived, so it is not drawn; at that width {near}'s upper bound "
    "would reach about {near_crossed:.3f} and cross the reference, and the three low items "
    "would reach the band as well. The comparison the panel draws therefore holds at the "
    "one-axis interval, not at the wider one. Each point estimate and both interval bounds "
    "are drawn to scale and are tabulated in the SI; the panel prints no pass rate, because "
    "the narrowest interval it draws is about plus or minus 0.028. "
    f"Each item could be marked on {CEILING} cells ({TRACES} traces x {REVIEWERS} "
    "reviewers); dot area is linear in the printed count, {n_lo} to {n_max}, and the rest "
    "are n/a or abstentions (the SI figure gives the split per item). Dot area is coverage "
    "and NOT the weight or precision a forest plot would give it: BIO-5 carries 113 marks "
    "and the widest interval in the panel, BIO-6 carries 64 and a narrower one. "
    f"A {DAGGER} beside a code marks an item that applies only when the run did a "
    f"particular thing; the panel keys the mark at its foot and panel b groups the same "
    f"six items under its own head. {GATING_CAVEAT}. {GATE_DEPENDENCY[1]} is judged "
    f"only on the runs where {GATE_DEPENDENCY[0]} is yes, which is why it carries the "
    "fewest marks; panel b draws that dependency. Gwet's AC1 per item is in panel b."
)

# --------------------------------------------------------------------------------------
# Type.  One title, one run, one colour.  It states the FINDING (R7) and states it against
# the band the panel draws, not against a point estimate drawn as if it were exact.
# Round 7 bundled VER-1, which clears the point estimate by 0.0064 = 1.2 mm, with three
# items that clear it by 17 to 24 mm.
# --------------------------------------------------------------------------------------
TITLE = ("Three items fall wholly below the overall rate's 95% interval; "
         "all three apply only sometimes")

#: The quantity, and nothing else. Round 7 hung the whole resampling sentence off the axis,
#: 16 words whose second clause was identical for all fifteen rows; round 9 still spent
#: eight tokens on the denominator, which the design spec states once in the footer.
X_NAME = "judged pass rate"

#: The resampled axis, as a key beside a specimen interval rather than as a sentence on the
#: axis. Round 7's blocker was a drawn string that handed the interval to reviewer-to-
#: reviewer variation; `check_drawn_axis_name` asserts exactly one drawn string names the
#: resampled axis and that no drawn string puts the reviewer count against the interval.
CI_KEY = f"95% CI resamples {TRACES} traces"

#: The one column head. Only the part set ON the column, because a right-aligned head is
#: registered to its column by its right edge and everything left of that edge reaches back
#: over whatever is there. Round 11 set "marks of 170" on the edge, 11.8 mm wide against
#: 3.3 mm of digits, so the head started 5.1 mm left of where the longest label ends and
#: opened over the item names. "marks" is 5.5 mm and starts 1.0 mm clear of them.
HEAD_N = "marks"
#: The ceiling, and what it is made of, running RIGHT from the column's edge into the empty
#: half of the head line. A mark is one reviewer on one trace, so 168 is not a sample size;
#: round 10 printed 170 in the head and 34 in the interval key and stated no relation
#: between them, so a reader could take an interval as resting on 167 marks.
#:
#: The reviewers are named HUMAN, at a cost of 7.0 mm. The SI figure sets these five against
#: ten simulated personas on the same fifteen items, so "5 reviewers" in a figure from that
#: paper does not say which five, and the one panel that carries the headline pass rate is
#: the worst place in the paper to leave it open.
HEAD_N_TAIL = f" of {CEILING} ({TRACES} traces x {REVIEWERS} human reviewers)"
#: What the dot's area means AND WHAT IT DOES NOT, set over the dots on the TITLE's own
#: baseline at the right margin.
#:
#: The panel borrows the forest plot's form -- one row per item, a dot inside an interval --
#: and in that form a dot's area means weight or precision. Here it means coverage, and on
#: these numbers the two run OPPOSITE: BIO-5 carries 113 marks, a 1.45 mm dot and the
#: widest interval in the panel (0.4034 to 0.7255), while BIO-6 carries 64 marks, a 1.09 mm
#: dot and a narrower one. A reader who applies the convention reads the panel backwards on
#: the two rows the title is about. The positive mapping alone does not stop that, which is
#: what round 13 drew: "dot area = marks" denies nothing.
#:
#: THE DENIAL DOES NOT FIT ON THE HEAD LINE. It measures 29.2 mm at 6 pt against 18.8 mm of
#: head line free between the band's upper bound and the right margin, and the two numbers
#: in front of it are positional -- each bound is centred on its own band edge -- so neither
#: may move. Widening the gap means pulling the plot box further off the margin, which at
#: the width that fits 29.2 mm leaves a 17 mm dead strip right of the axis maximum and
#: narrows the scale the title's claim is measured on.
#:
#: The TITLE's baseline has the width. The title ends at 121.5 mm and the right margin is at
#: 165.6 mm, so a 29.2 mm block right-aligned at the margin starts at 136.4 mm: 14.9 mm of
#: white after the title, and standing over the twelve upper dots, which span 127.0 to
#: 151.2 mm. It is 6 pt in the chrome grey against an 8 pt near-black title, one line above
#: the head line rather than in it, so it reads as a corner key and not as a second clause
#: of the finding. `check_size_key` asserts the registration, the clearance and the denial.
SIZE_KEY = "dot area = marks, not precision"
#: The least white the key may leave between itself and the title's last glyph. Two 6 pt
#: blocks on one baseline read as a series at about 5 mm; this is three times that, and the
#: title is a size and an ink away besides.
GAP_SIZE_TITLE = 0.40           # inches, 10.2 mm
#: The reference's head, in three objects on one baseline. `main` computes the rate as
#: sum(yes) / sum(n) over the fifteen rows and asserts it against the stored value, so it is
#: a mark-weighted mean of the plotted rows and not an external benchmark, and the sentence
#: says so. The sentence sits in the empty left half of the head line: round 10 right-aligned
#: the whole head at the margin, which landed "0.854" 0.3 mm from the dashed line and both
#: bounds 17.1 mm right of the edges they name.
#: It no longer ends "; 95% CI". The TITLE names the band -- "the overall rate's 95%
#: interval" -- one baseline above this one and 2 mm of ink away, so the clause restated a
#: thing the reader had just read, and the 7.3 mm it cost is what the head line needed when
#: the plot box moved 8 mm left. `check` asserts the title still carries "95% interval",
#: because that string is now the only one that names what the band is.
REF_LABEL = "overall, {n} items pooled: {ov:.3f}"
#: The band's two bounds, each set AT its own edge and outside the band. The band is 8.4 mm
#: wide and one bound is 4.8 mm, so three numbers cannot be positioned on three features;
#: the two that the title's claim rests on get the positions and the point estimate stays
#: in the sentence.
REF_BOUND = "{v:.3f}"
GATE_PHRASE = "only sometimes"
#: THE DAGGER'S KEY, which round 12 dropped and the round-12 review called a blocker.
#:
#: Six daggers printed on six rows and no drawn string said what they meant. The one line
#: that touches the property is the title's second clause, "all three apply only sometimes",
#: which names THREE, so a reader who counted the marks met a six against a three and took
#: the three. Worse, a dagger in a table is a footnote call: the eye goes to the foot of the
#: panel, and the foot carried the interval key and the axis name and no footnote. Round 12
#: justified the drop with "panel b sets the same dagger against the same property"; panel b
#: sets an ASTERISK and asserts that no dagger is set there, and panel b's own comments
#: assume this panel carries the key. Both panels believed the other one keyed it.
#:
#: It is keyed at the FOOT, on the tick labels' baseline, left of the axis and under the
#: column of daggers, which is where a reader of a footnote call looks. It carries the COUNT
#: because the count is what the title's "three" collides with.
GATE_KEY = f"{DAGGER} applies {GATE_PHRASE} ({len(GATED)} items)"

# --------------------------------------------------------------------------------------
# Accent.  A value, not a hue.  Nothing in this panel is coloured: the finding is a value
# step between the three low rows and the rest, and it survives a greyscale press unchanged.
# Data prints darker than chrome at every level; `check_ink` asserts both halves.
# --------------------------------------------------------------------------------------
LOW = STRUCT["text"]            # the three items wholly below the band: dot
#: Round 9 drew these at STRUCT["muted"] against the other twelve at GREY["mid"], a 9% luma
#: step at a 0.25 mm stroke. A press does not hold 9%, so the step was a second encoding of
#: the title's binary that only the screen could read. The three low rows' intervals now
#: carry their dot's own ink and the step is 42%.
LOW_CI = LOW                    # the three items wholly below the band: interval
PLAIN = GREY["mid"]             # every other item: dot, and the specimen dots
PLAIN_CI = GREY["mid"]          # every other item: interval
SPINE_INK = GREY["rule"]        # the bottom spine: the lightest ink on the panel
#: The alternate-row tint, which is what carries a row across the panel now that the leader
#: is gone. It is an AREA, so it reads as a stripe and never as the horizontal line the
#: interval draws on the same baseline; that is the property the leader could not have, and
#: it is why the leader was a blocker in two consecutive rounds.
#:
#: THE STEP IS 8%, NOT 6% (round-13 review 4). At `tint(..., 0.895)` the stripe rendered at
#: level 240 against paper 255, a 5.9% step, and six of the twelve upper rows are bare paper
#: between two tinted ones, so on a light press run that drops the stripe the rows lose the
#: only ink that holds them across the 66 mm between a row's own cells. At level 235 the
#: stripe survives a light run and still prints 23 levels lighter than the band at 212, so
#: the band stays a separate object where the two overlap. It is derived from an agstyle
#: grey rather than written as a hex (R9).
ROW_TINT = tint(GREY["text"], 0.862)
#: The dashed reference is NOT chrome. The title's claim is checked against it, so it has to
#: survive an uncoated press and a greyscale laser print. It is darker than the band by 40%
#: of luma and lighter than the three rows that carry the finding by 30%, so it reads as a
#: reference and never as the argument. `check_ink` asserts both numbers. It is a NEUTRAL
#: grey: STRUCT["muted"] gives the same luma and prints visibly cool, and a hue on the one
#: line the title rests on invites a reader to look for a meaning in it (R10).
REF_INK = GREY["text"]
#: The overall rate's own 95% interval, behind everything. Round 9 used GREY["faint"], a 10%
#: step from paper over a 5.7 mm strip, which a laser print can drop; the title then rests
#: on a mark the reader cannot see. GREY["band"] is a 17% step.
BAND = GREY["band"]

#: TWO INK LEVELS FOR TYPE, and which one a string gets is decided by whether a reader
#: reads a VALUE off it (round-12 review 5).
#:
#: Round 12 set every load-bearing number that was not a row label in GREY["text"], level
#: 110, which at 6 pt in a Light face renders a median ink of 146/255. That covered the
#: counts column, whose number the design spec calls mandatory, and the four tick labels a
#: reader reads a pass rate off. The item labels on the SAME baselines printed at level 35,
#: median ink 111, so the count was 32 levels lighter than the four words beside it and the
#: tick labels carried the weight of the footer. On a greyscale laser proof or uncoated
#: stock the thin strokes of 6 pt Light at 57% grey are the first ink the panel loses.
#:
#: NUM_INK is the data weight: the fifteen row labels, the fifteen counts, the four tick
#: labels, and the dagger that flags a row. CHROME_INK is apparatus: the head line, the
#: interval key and the dagger key's own words. Nothing a reader reads a value from is set
#: in CHROME_INK. `check_text_ink` walks the rendered strings and asserts the split.
NUM_INK = STRUCT["text"]
CHROME_INK = GREY["text"]

# --------------------------------------------------------------------------------------
# Geometry, in inches.  Every band is named and the height is their sum (R1).
# --------------------------------------------------------------------------------------
W = width_in("full")
M_R = 0.17

#: One left edge for the title, the fifteen codes and the first key on the bottom line.
#: Panel b sets its codes within 0.5 mm of this, so the two tables read as one stack.
X_LEFT = 0.335

#: EACH code to the dagger that flags it. Round 11 set the six daggers in a shared column
#: sized on the widest code, which left 2.0 mm after a BIO code and 1.1 mm after a wider DEC
#: one, so "BIO-7  †" read as a detached mark rather than as a flag on that code. The gap is
#: the same for every row now and the six daggers run ragged, which costs nothing because
#: the column carries no head.
GAP_DAG = 0.036                 # inches, 0.9 mm
GAP_CODE = 0.080                # the widest dagger to the label column
#: Label column to the marks column. Round 9 set 0.380 in here and another 0.360 in to a
#: pass-rate column, so one row crossed up to 23 mm of bare paper between two of its own
#: cells at a 2.96 mm pitch. Both gutters are about 3 mm now, and the marks column's head
#: is wider than its digits and overhangs left into this gutter, which is what a
#: right-aligned column head is for.
GAP_LAB = 0.120

#: The plot box is DECLARED, not left over. The declared width sets what the argument is
#: drawn at: 3.75 in is 154 mm per unit of pass rate, so the tightest of the title's three
#: clears the band by 9.6 mm, VER-1's upper cap stops a visible 3.1 mm inside it, and the
#: band itself is an 8.0 mm object rather than the 5.8 mm sliver round 9 drew. Round 12 drew
#: 4.00 in with the box flush to the right margin, which is what put the axis maximum on the
#: row tint's own right edge; see `TINT_OVERRUN`.
W_PLOT = 3.75
#: What the junction between the marks column and the plot may measure. It is derived, not
#: set, because the columns are sized from the strings they must hold. The row tint runs
#: under it, so it is a gutter rather than a void; what it may not do is close up against
#: the lowest cap on the axis.
GAP_N_RANGE = (0.30, 0.70)

PITCH = 0.116                   # one rubric item

#: `keys` is its own band. Round 9 put the three key blocks and the axis name on one
#: baseline, which left the size key about 23 characters before it ran into the axis name;
#: naming the size channel (review 1) needs 27. The keys drop below the axis name and get
#: the full width.
#: The axis name sits on the key baseline, centred under its own plot box, so the foot
#: carries two lines of 6 pt grey rather than three. Round 10 gave it a 3.2 mm band of its
#: own for three words.
BANDS = dict(
    top_pad=0.012, title=0.132, title_gap=0.055, head=0.100, head_gap=0.092,
    rows=15 * PITCH, axis=0.168, keys=0.120, bot_pad=0.022,
)
#: ONE head baseline. Round 9 carried three -- the reference's sentence, the column heads,
#: and the band's two bounds a row pitch above row 1 in the row numbers' own size and ink --
#: inside a 3.5 mm strip, and the strip read as a sixteenth row with a stepped right half.
HEAD_LO = 0.082                 # from the head band's top to the one head baseline

#: The slot the panel is PLACED in, in millimetres. THE DECISION IS CLOSED: 62.0 mm, the
#: panel's own built height, which is what `assemble.py` stacks it at.
#:
#: The brief asked for about 53 mm. Fifteen 6 pt rows cannot be made to fit it: squeeze the
#: pitch until `check_row_spacing`'s 1.2 pt floor is exactly met and the panel still stands
#: at about 56.6 mm, and placing a 62.0 mm file in a 53 mm slot sets every 6 pt string at
#: 5.1 pt, below this panel's own floor for fifteen labels, fifteen counts and four tick
#: labels. The two ways to 53 mm are both the author's, not this script's: cut rows to the
#: SI, which deletes the six conditional items the title's claim is about, or re-cut the
#: figure. Neither is taken, so Figure 2's page budget carries 62.0 mm for panel c.
#: `check_placed_height` recomputes the floor from the RENDERED type and fails if this is
#: ever set below it, so the decision cannot be undone by a constant.
PLACED_H_MM = 62.0
#: The white between two row labels, in points, that this panel will not go below. It is
#: both `check_row_spacing`'s floor and the thing that sets the height floor above.
MIN_ROW_WHITE_PT = 1.2

# --------------------------------------------------------------------------------------
# Encoding constants.
# --------------------------------------------------------------------------------------
#: The axis is truncated: the data span 0.403 to 0.985 and a dot plot may be truncated.
#: The rule starts at X_LO and every tick is one step of XSTEP, so the spacing is uniform
#: and the axis cannot be read as carrying a break.
X_LO, X_HI = 0.38, 1.00
XSTEP = 0.20
XTICKS = (0.40, 0.60, 0.80, 1.00)
#: Diameter in points of the best-covered item. Round 10 drew 5.6 pt, a 1.98 mm disc that
#: carried the visual weight a forest plot gives to precision. 5.0 pt puts the range at
#: 1.09 to 1.76 mm, near the one diameter review 3 asked for, and the count stays printed.
D_MAX = 5.0
CAP = 1.2                       # interval cap half-length, points
#: THERE IS NO HALO (round-13 review 8). Round 13 put a 0.1 mm white stroke under BIO-2's
#: caps, because its lower bound 0.8551 sits 0.15 mm from the overall rate 0.8541 at this
#: scale. It rendered as two 1 px slivers, 0.085 mm each, which cannot separate a 0.25 mm
#: cap from a 0.32 mm line 0.17 mm away at 170 mm print; what it did do was thin the dashed
#: reference from 0.34 to 0.17 mm over the cap's height, so the one visible effect was a
#: dropped dash in the line the title's claim rests on. The cap prints in its own ink and
#: the two values are stated in the legend, which is the only place a reader can separate
#: 0.8551 from 0.8541.

#: The dashed reference. Round 9 drew 0.6 pt with 0.56 mm gaps in a grey 20% off the band,
#: and the title's claim is checked against that line. 0.9 pt with a 3.0 pt dash holds on an
#: uncoated press. The spine stays at its 0.4.
REF_LW = 0.9
SPINE_LW = 0.4

#: The dash pattern IN PRINTED POINTS, which is what a press holds and what a reviewer
#: measures. Matplotlib multiplies a dash tuple by the line width before the renderer sees
#: it (`matplotlib.lines.scale_dashes`), so a pattern written in points prints at
#: `width` times its stated length: round 11's (3.0, 1.4) at 0.9 pt laid down 2.88 pt of ink
#: on a 3.84 pt period. The pattern is declared here and divided by the width below, and
#: `check_dash_render` rasterises the line and measures what came out.
REF_DASH_PT = (3.0, 1.4)
REF_DASH = tuple(d / REF_LW for d in REF_DASH_PT)

#: The alternate-row tint's geometry. It starts a little left of the code column so the code
#: is not flush with the stripe's edge, and runs to the right margin, which is now
#: TINT_OVERRUN past where the
#: axis rule ends. One PITCH tall, so the stripes abut and the untinted rows are stripes of
#: paper the same height.
TINT_LEAD = 0.055               # inches, 1.4 mm left of the code column
#: Which rows carry it. Row 0 is tinted, so no two adjacent rows are both bare and the
#: bottom row sits on the spine in a stripe.
TINT_FIRST = 0
#: HOW FAR THE TINT RUNS PAST THE AXIS MAXIMUM, which is the whole of round 12's review 3.
#:
#: Round 12 anchored the plot box to the right margin, so the axis rule ended at 165.69 mm
#: and the stripe at 165.61 mm: the stripe's right edge was the ONLY vertical edge in the
#: plot region that coincided with the axis maximum. On BIO-5, the row the title is about,
#: the black interval stopped at 120.8 mm and a 2.96 mm grey rectangle on the same baseline
#: ran on to 1.00. At a glance that is a bar reading 1.00.
#:
#: The cure is to make the stripe overrun the scale at BOTH ends. It already started 57 mm
#: left of the axis origin; the plot box stops short of the right margin while the stripe
#: still runs to it, so the stripe brackets the rule and cannot terminate on a value.
#: `check_tint_overrun` asserts both overruns on the rendered marks.
#:
#: IT ALSO SETS WHERE THE BAND'S TWO BOUNDS PRINT, and that is what fixes its value. Each
#: bound is centred on its own band edge, so the band's position decides the bounds' edges,
#: and the dot-area key is right-aligned at the margin one baseline above them. At 8.0 mm
#: the key's left edge landed 0.10 mm from the upper bound's: a shared left edge, which is
#: the strongest table cue this panel has and the one `check_heads_over_own_column` exists
#: to stop. The bounds sit 3.05 mm apart, so the key's left edge cannot be parked BETWEEN
#: them with clearance on both sides, and the title's own end caps the key at 33.9 mm, so
#: it cannot be made long enough to clear them on the left. At 6.60 mm the band prints
#: 1.4 mm further right and the key's left edge clears the lower bound's right edge by
#: 1.55 mm and the upper bound's left edge by 1.50 mm, both twice the 0.76 mm at which this
#: panel calls two edges shared. The cost is 1.4 mm added to the empty region.
#: `check_size_key` asserts the clearances and names this constant when they fail.
TINT_OVERRUN = 0.260            # inches, 6.6 mm

#: The longest run of bare paper a reader may meet along a row, from the label to the row's
#: OWN LOWER CAP. Round 11 stopped measuring at the plot box, an edge the panel never draws,
#: and so reported 8.0 mm while the reader crossed 91.6 mm. A row may exceed this ONLY if
#: its own tint runs under the whole span, which `check_bare_runs` checks rather than
#: assumes; an untinted row is bounded by a tinted row above and below.
MAX_BARE_RUN = 0.315            # inches, 8.0 mm

#: The clearance the x tick labels need under them before the axis name starts. Round 7
#: left 0.17 mm and the two lines of 6 pt grey read as one block.
MIN_LABEL_CLEAR = 0.040         # inches, just over 1.0 mm

#: Gap from the key's one specimen mark to the words beside it, and the mark's rise above
#: the baseline. At 0.024 in the specimen's right cap sat 0.61 mm from the "9" of "95%",
#: which at 170 mm print reads as the mark touching the word it keys; 1.0 mm is about the
#: width space this face sets and reads as a space.
KEY_PAD = 0.040
KEY_DY = 0.021
#: The key line carries TWO blocks now: the interval specimen at the left margin and the
#: axis name centred on its own plot box. Round 11 put four 6 pt blocks of grey on it in one
#: ink at one size, so the only thing that said "this one is the axis name" was a gap 2.2x
#: the others, and two of the four ran under the plot box, one of them under the 0.4 tick.
#: The axis name must still clear the key beside it by more than this.
KEY_NAME_GAP = 0.40
#: The specimen interval's half-width on that line.
CI_KEY_HALF = 0.060

#: The head line's one SETTABLE distance: how far the reference's sentence is held off the
#: band's lower bound. Nothing else on that line is set by a gap. The marks head sits on its
#: column's right edge, the two bounds sit on the band's own edges, and `check_head_anchors`
#: asserts each of those registrations. Round 12 ran three blocks left to right on this one
#: gap and let the fourth distance fall where it fell: 12.02 mm, about twice the others,
#: which is what ranked the blocks for the reader.
#:
#: IT IS 7.5 mm, NOT 5.3 (round-13 review 3). The head line ends in three numbers -- 0.854
#: in the sentence, then the band's two bounds -- and at 5.3 mm the gap in front of the pair
#: measured 5.59 mm against 3.30 mm inside it, a ratio of 1.7, which is too small to bind
#: the pair. The two bounds carry their value by POSITION, each centred on its own band
#: edge; 0.854 does not, and it sits where the scale below reads 0.746 to 0.777. A reader
#: who takes the positional rule from the pair misreads the third number. At 7.2 mm the
#: ratio is 2.5 and the sentence still starts 4.0 mm clear of the marks head, which is the
#: other block it must not run into.
GAP_HEAD = 0.285                # inches, 7.2 mm
#: The least a head's ink may start from a column anchor it does not head.
MIN_HEAD_OFF_COLUMN = 0.118     # inches, 3.0 mm


def geometry():
    """Band tops, in inches from the figure's top edge, plus the total height."""
    y, top = 0.0, {}
    for name, h in BANDS.items():
        top[name] = y
        y += h
    return top, y


_TEXT_W: dict = {}


def text_w(strings, fontsize, family=None):
    """Width in inches of the widest string, measured in the font that will print it.

    Estimating a label box from a character count is how a label collides with the plot
    the one time the font falls back from Avenir Light to Nunito Sans.

    The probe figure is built at the SAVE dpi, not the screen dpi. Agg hints each glyph
    advance to the device grid, so a string measured at 150 dpi comes out about 1.5 pt
    narrower than the same string drawn at 300 dpi.
    """
    key = (tuple(strings), fontsize, family)
    if key in _TEXT_W:
        return _TEXT_W[key]
    kw = {"fontfamily": family} if family else {}
    f = plt.figure(figsize=(1, 1), dpi=matplotlib.rcParams["savefig.dpi"])
    r = f.canvas.get_renderer()
    out = max(f.text(0, 0, s, fontsize=fontsize, **kw).get_window_extent(renderer=r).width
              for s in strings) / f.dpi
    plt.close(f)
    _TEXT_W[key] = out
    return out


def luma(colour):
    """Rec.601 luminance in 0-1, the quantity a greyscale press keeps."""
    r, g, b = mcolors.to_rgb(colour)
    return 0.299 * r + 0.587 * g + 0.114 * b


def check_contrast(min_sep=0.25):
    """Fail the build if the low row's dot stops printing darker than a plain one."""
    sep = luma(PLAIN) - luma(LOW)
    assert sep > min_sep, (f"the low row's dot must print clearly darker: luma "
                           f"{luma(LOW):.3f} vs {luma(PLAIN):.3f}, separation {sep:.3f}")
    return sep


def check_ink(min_sep=0.10, min_band_step=0.12, min_dash_step=0.20, min_ref_head=0.25):
    """Every step a press has to hold, as a number.

    Round 9's band was a 10% step from paper over a 5.7 mm strip and the dashed reference a
    20% step from the band at 0.6 pt. The title says three items "fall wholly below the
    overall rate's 95% interval", so both marks are load-bearing, and on uncoated stock or a
    laser print either could drop out. Four steps are asserted:

    * the spine, which is pure chrome, prints lighter than every data mark;
    * the band prints at least *min_band_step* of luma below the paper;
    * the dashed reference prints at least *min_dash_step* below the band it sits in;
    * the dashed reference stays at least *min_ref_head* lighter than the accent, so the
      reference can never outrank the three rows it is there to judge.
    """
    data = {LOW, LOW_CI, PLAIN, PLAIN_CI}
    chrome = {SPINE_INK, ROW_TINT, BAND}
    assert not (data & chrome), f"a data mark shares an ink with the chrome: {data & chrome}"
    assert REF_INK not in data, (
        f"the dashed reference now prints in a data ink, {REF_INK}; the reference and the "
        "rows it judges must not be one value")
    sep = min(luma(c) for c in chrome) - max(luma(c) for c in data)
    assert sep > min_sep, (f"the faintest data ink is only {sep:.3f} luma from the chrome; "
                           "push the chrome back or darken the interval")
    band_step = 1.0 - luma(BAND)
    assert band_step > min_band_step, (
        f"the reference band is only {band_step:.3f} of luma below the paper; an uncoated "
        f"press loses it and the title's claim loses the mark it rests on")
    dash_step = luma(BAND) - luma(REF_INK)
    assert dash_step > min_dash_step, (
        f"the dashed reference is only {dash_step:.3f} of luma below the band it sits in; "
        "at 0.9 pt with gaps that is a smudge, not a line")
    head_room = luma(REF_INK) - luma(LOW)
    assert head_room > min_ref_head, (
        f"the dashed reference is within {head_room:.3f} of luma of the accent; the "
        "reference would read as the argument rather than as what the argument is judged "
        "against")
    assert luma(BAND) > luma(SPINE_INK), (
        "the reference band prints as dark as the spine; a reader will read the band as a "
        "mark rather than as the line's uncertainty")
    # The row tint is the lightest ink on the panel and has to stay there. Too light and a
    # laser print drops the stripe that now carries every row; too dark and it competes with
    # the band, which is the mark the title's claim rests on.
    tint_step = 1.0 - luma(ROW_TINT)
    assert 0.035 < tint_step < 0.090, (
        f"the row tint is a {tint_step:.3f} step from paper; a zebra stripe wants 0.04 to "
        "0.06, light enough to carry no meaning of its own and heavy enough to print")
    over_tint = luma(ROW_TINT) - luma(BAND)
    assert over_tint > 0.08, (
        f"the reference band is only {over_tint:.3f} of luma darker than the row tint it is "
        "drawn over; on a tinted row the band would stop reading as a separate object")
    return sep, band_step, dash_step, tint_step


def measure_dash(dash, lw, colour, dpi=300):
    """Rasterise ONE dashed line and measure what the renderer actually laid down.

    `matplotlib.lines.scale_dashes` multiplies a dash tuple by the line width before the
    renderer sees it, so a pattern written in points prints at *lw* times its stated
    length. Round 11's REF_DASH = (3.0, 1.4) at 0.9 pt laid 2.88 pt of ink on a 3.84 pt
    period, and the build's printed clearance in "dash periods" was computed from the
    unscaled numbers. A constant cannot be trusted about its own rendering, so this
    measures the raster: dash on-length, period, and the darkest step the line reaches
    from paper.

    Returns (on_pt, period_pt, darkest_step).
    """
    import numpy as np
    f = plt.figure(figsize=(0.5, 1.5), dpi=dpi)
    a = f.add_axes([0, 0, 1, 1])
    a.set_axis_off()
    a.set_xlim(0, 1)
    a.set_ylim(0, 1)
    a.plot([0.5, 0.5], [0.0, 1.0], color=colour, lw=lw, ls=(0, dash), dash_capstyle="butt")
    f.canvas.draw()
    buf = np.asarray(f.canvas.buffer_rgba())[:, :, :3]
    plt.close(f)
    col = buf[:, buf.shape[1] // 2].mean(axis=1) / 255.0
    ink, runs, i = col < 0.995, [], 0
    while i < len(ink):
        j = i
        while j < len(ink) and ink[j] == ink[i]:
            j += 1
        runs.append((bool(ink[i]), j - i))
        i = j
    inner = runs[1:-1]                      # the first and last run are clipped by the edge
    on = [n for state, n in inner if state]
    off = [n for state, n in inner if not state]
    assert on and off, f"the pattern {dash} at {lw} pt did not render as a dashed line"
    to_pt = 72.0 / dpi
    return (float(np.median(on)) * to_pt,
            (float(np.median(on)) + float(np.median(off))) * to_pt,
            1.0 - float(col.min()))


def check_dash_render(min_frac=0.80, min_step=0.25):
    """The dashed reference must print the pattern the constant NAMES (review 3).

    The declared pattern is in printed points; the panel divides it by the line width
    before passing it, because matplotlib multiplies it back. This asserts the rendered
    on-length against the declared one and the darkest step against the paper, so a dash
    that drops out on an uncoated press fails the build rather than the press.
    """
    on_pt, period_pt, step = measure_dash(REF_DASH, REF_LW, REF_INK)
    want_on, want_period = REF_DASH_PT[0], sum(REF_DASH_PT)
    assert on_pt > min_frac * want_on, (
        f"the dashed reference declares a {want_on:.2f} pt dash and renders {on_pt:.2f} pt; "
        "divide the pattern by the line width before passing it")
    assert period_pt > min_frac * want_period, (
        f"the dashed reference declares a {want_period:.2f} pt period and renders "
        f"{period_pt:.2f} pt")
    assert step > min_step, (
        f"a single dash reaches only a {step:.2f} step from paper; at {REF_LW} pt on "
        "uncoated stock the line the title's claim rests on drops out")
    return on_pt, period_pt, step


def check_no_hue():
    """The panel carries no family hue, and the round-5 review's reason stays checkable.

    Family is panel b's axis. Here the three tinted chip fills separated by 0.05 luma, so a
    greyscale press lost the hue and lost nothing, while three saturated edges competed
    with the value step that does carry the argument. Panel b keeps its chips.
    """
    used = {LOW, LOW_CI, PLAIN, PLAIN_CI, SPINE_INK, REF_INK, BAND, ROW_TINT, GREY["text"]}
    clash = used & set(FAMILY.values())
    assert not clash, f"a family hue is drawn in panel c: {clash}"
    spread = max(luma(tint(c, 0.80)) for c in FAMILY.values()) - \
        min(luma(tint(c, 0.80)) for c in FAMILY.values())
    assert spread < 0.10, (f"the chip tints now separate by {spread:.3f} luma in greyscale; "
                           "the hue may be worth its ink again, revisit review 5")
    return spread


def dot_diam(n, n_max):
    """Dot diameter in points. Area is linear in judged-n, so the ink is the evidence."""
    return D_MAX * (n / n_max) ** 0.5


def x_of(value, x_plot, w_plot):
    """Inches from the figure's left edge for a value on the pass-rate axis."""
    return x_plot + (value - X_LO) / (X_HI - X_LO) * w_plot


# --------------------------------------------------------------------------------------
# Marks.  One function per visual block (R2).
# --------------------------------------------------------------------------------------

def dot(ax, x, y, d, colour, zorder=4):
    """One opaque filled dot of diameter *d* points.

    It carries no white halo. The halo existed to stop the dashed reference showing through
    a dot, which an opaque marker above the line already does, and on the reference band it
    would print as a white ring around every dot that sits on the band.
    """
    ax.scatter([x], [y], s=d ** 2, facecolors=colour, edgecolors="none", zorder=zorder)


def interval(ax, lo, hi, p, y, colour):
    """The 95% interval as a thin line with short caps, under the dot.

    EVERY CAP PRINTS IN ITS OWN INK. Round 13 put a white underlay under BIO-2's caps,
    whose lower bound lands 0.15 mm from the dashed reference, and the round-13 review
    measured what it bought: two 1 px white slivers, 0.085 mm each, which separate nothing
    at 170 mm, against a reference thinned from 0.34 to 0.17 mm over the cap's height. The
    only visible effect was a dropped dash in the line the title is checked against. The
    coincidence is a fact about the numbers and the legend states it as numbers.
    """
    return ax.errorbar([p], [y], xerr=[[p - lo], [hi - p]], fmt="none", ecolor=colour,
                       elinewidth=0.7, capsize=CAP, capthick=0.7, zorder=2)


def draw_title(ax, x, y):
    """The finding (R7), at BODY so it outranks the 6 pt lines below it."""
    t = ax.text(x, y, TITLE, ha="left", va="baseline", fontsize=BODY, color=STRUCT["text"])
    return t, x + text_w([TITLE], BODY)


def draw_ci_key(ax, x_left, y):
    """A specimen interval and the axis it resamples, beside each other (R4).

    This is the sentence round 7 set on the x axis, turned into a mark plus four words. The
    full method line, reviewers included, is in `LEGEND`.
    """
    xc = x_left + CI_KEY_HALF
    # No centre dot. Round 8 drew one at 1.19 mm, 0.08 mm from the "64" size specimen on
    # the same line and 24 mm from it, so the key line read as three size steps of which
    # one carried no number. A capped segment already reads as an interval.
    ax.errorbar([xc], [y - KEY_DY], xerr=[[CI_KEY_HALF], [CI_KEY_HALF]], fmt="none",
                ecolor=PLAIN_CI, elinewidth=0.7, capsize=CAP, capthick=0.7)
    x = xc + CI_KEY_HALF + KEY_PAD
    ax.text(x, y, CI_KEY, ha="left", va="baseline", fontsize=SMALL, color=CHROME_INK)
    return x + text_w([CI_KEY], SMALL), [xc + CI_KEY_HALF]


def ref_text(ref):
    """The reference's sentence: the number, and where it comes from."""
    return REF_LABEL.format(n=len(ITEMS), ov=ref["judged"])


def draw_size_key(ax, x_right, y):
    """The dot-area mapping AND its denial, on the TITLE's baseline at the right margin.

    A dot inside an interval in a row of items is the forest plot's glyph, and there a dot's
    area means weight or precision. Here it means coverage, and on BIO-5 against BIO-6 the
    two run opposite, so a reader who applies the convention reads those two rows backwards.
    The correction has to be a DENIAL and it has to stand by the glyph; "dot area = marks",
    which round 13 drew on the head line, is the positive half and denies nothing.

    The denial is 29.2 mm and the head line has 18.8 mm free right of the band's upper
    bound, which is a position neither bound may leave. The title's baseline has 44.1 mm
    free after the title's last glyph, so the block sits there: right-aligned at the margin,
    over the twelve upper dots, 6 pt chrome grey under an 8 pt near-black title.
    """
    return ax.text(x_right, y, SIZE_KEY, ha="right", va="baseline", fontsize=SMALL,
                   color=CHROME_INK)


def draw_heads(ax, y, x_n, band, ref):
    """ONE head baseline. EVERY BLOCK IS ANCHORED TO THE THING IT NAMES (review 6).

    Round 12 set five blocks in one size and one grey whose only ranking was the width of
    the gaps between them: 5.84, 5.59, 12.02 and 3.90 mm. The single cue that said "0.827"
    and "0.879" had left the sentence series was a 12.02 mm gap, about twice the others.
    Nothing is sequenced on this line now. Each block is registered to a feature, and the
    build asserts the registration rather than asserting that the gaps match:

    `n` is the marks column's head, right-aligned on the column's right edge. Only "marks"
    is set on the edge; the ceiling and its decomposition run right into the empty half of
    the line. Round 11 set the whole of "marks of 170" on the edge, which opened the head
    5.1 mm back over the longest item label.

    `ref` is the reference's sentence, RIGHT-aligned to end GAP_HEAD before the lower
    bound. Round 12 left-aligned it after the marks head, which is what opened the 12.02 mm
    gap in front of the bounds.

    `lo` and `hi` are the band's bounds, each CENTRED on its own edge, so a reader who reads
    the head by position reads it correctly. Round 10 printed both 17.1 mm right of the
    edges they name, over dots at a pass rate near 0.93, so a reader who trusted the
    alignment read the band as 0.92 to 0.98. Setting each bound beside its edge instead of
    on it was tried and failed differently: the two bounds then sat 8.4 mm apart, the band's
    own width, and the pair stopped reading as a pair.

    The dot-area key is NOT on this line. It carries a denial now, which is 29.2 mm against
    the 18.8 mm this line has free right of the upper bound, and it moved to the title's
    baseline where the width is. The line therefore ends on the band's own two bounds, and
    the three numbers a reader meets left to right are the sentence's 0.854 and then the
    pair, with 7.5 mm in front of the pair against 3.3 mm inside it.

    Returns the heads by name, for the geometric checks.
    """
    heads, x_head = {}, x_n - text_w([HEAD_N], SMALL)
    heads["n"] = ax.text(x_head, y, HEAD_N + HEAD_N_TAIL,
                         ha="left", va="baseline", fontsize=SMALL, color=CHROME_INK)
    w_lo = text_w([REF_BOUND.format(v=ref["ci"][0])], SMALL)
    heads["ref"] = ax.text(band[0] - w_lo / 2 - GAP_HEAD, y, ref_text(ref),
                           ha="right", va="baseline", fontsize=SMALL, color=CHROME_INK)
    heads["lo"] = ax.text(band[0], y, REF_BOUND.format(v=ref["ci"][0]), ha="center",
                          va="baseline", fontsize=SMALL, color=CHROME_INK)
    heads["hi"] = ax.text(band[1], y, REF_BOUND.format(v=ref["ci"][1]), ha="center",
                          va="baseline", fontsize=SMALL, color=CHROME_INK)
    return heads


def draw_gate_key(ax, x, y):
    """The dagger, and what it means, at the FOOT of the table (review 1, blocker).

    A dagger in a table is a footnote call, so its gloss belongs where a reader looks for a
    footnote: below the last row, under the column the marks are in. It sits on the tick
    labels' own baseline at the left, 15 mm clear of the plot box and 17 mm clear of the
    first tick label, so it reads as the table's foot rather than as an axis annotation.

    The mark is drawn as its own text object in the DATA ink, at the size and in the column
    the six rows use, and the gloss follows in the chrome ink. A key whose specimen is
    lighter than the mark it keys is a key for a different mark.

    Returns (the two text objects, the right edge in inches).
    """
    g = ax.text(x, y, DAGGER, ha="left", va="baseline", fontsize=GATE_PT, color=NUM_INK)
    x_words = x + text_w([DAGGER], GATE_PT) + GAP_DAG
    words = GATE_KEY.split(DAGGER, 1)[1].lstrip()
    t = ax.text(x_words, y, words, ha="left", va="baseline", fontsize=SMALL,
                color=CHROME_INK)
    return (g, t), x_words + text_w([words], SMALL)


def draw_axis_name(ax, x_centre, y):
    """The quantity, in the DATA ink so it outranks the key beside it (review 6).

    Round 12 set the axis name and the interval key at one size in one grey, so the string
    that names the panel's quantity carried no rank over a legend key and was identified
    only by being centred on the plot box. The name is what the fifteen dots are a measure
    OF; the key is apparatus. They now differ in ink as well as in position.
    """
    return ax.text(x_centre, y, X_NAME, ha="center", va="baseline", fontsize=SMALL,
                   color=NUM_INK)


def draw_row_tints(ax, y_rows, n_rows, x0, x1):
    """The alternate-row tint, on the CANVAS, under everything including the band.

    This is what carries a row across the panel. Twelve of the fifteen rows have their
    first mark 62 to 92 mm right of the table, at a 2.95 mm pitch, and the two devices
    tried before -- a leader to the lower cap, then a leader to the plot box -- both failed
    for the same reason: a leader is a horizontal line on the row's own baseline, which is
    the glyph the interval draws, so it either ran into the interval or stopped on an edge
    the panel never draws.

    A tint cannot be read as an interval, because it is an area and it is a row tall. It
    runs the FULL row, from a little left of the code column to the right margin, and the
    band is drawn over it so the band still reads as one object rather than as a striped
    one. An untinted row is a stripe of paper between two tinted rows, so every row is held
    along its whole length whether it carries the tint or not.

    What it may NOT do is stop on a value. Round 12 anchored the plot box to the same right
    margin, so the stripe's right edge landed on the axis maximum and a grey rectangle on a
    row's baseline in a plot about rates ended on 1.00. The box now stops TINT_OVERRUN
    short of the margin, so the stripe passes the end of the scale as well as its start.

    Returns {row index: (x0, x1)} for the rows that carry it.
    """
    spans = {}
    for i in range(TINT_FIRST, n_rows, 2):
        ax.add_patch(mpatches.Rectangle((x0, y_rows + i * PITCH), x1 - x0, PITCH,
                                        facecolor=ROW_TINT, edgecolor="none", zorder=-1))
        spans[i] = (x0, x1)
    return spans


def draw_rows(ax, cols, y_rows, order, short, hum, dag_x):
    """One row: the code, its dagger if the item is conditional, the label, the count.

    The code is plain text in a fixed-width column. It was a tinted family chip until the
    round-5 review measured the three fills at 0.05 luma apart: the hue said BIO / DEC /
    VER, which the chip's own text already said, and family is panel b's axis.

    The dagger is set GAP_DAG after ITS OWN code, so the six run ragged. Round 11 gave them
    a shared column sized on the widest code, which put a BIO dagger 2.0 mm from its code
    and a DEC dagger 1.1 mm from its own, and at 2.0 mm the mark reads as detached. Round 8
    drew the same property as a tick 88 to 155 mm left of the dots it qualifies, and three
    adjacent ticks printed as a dashed left rule.
    """
    labels, counts, daggers, codes = {}, {}, {}, {}
    for i, code in enumerate(order):
        y = y_rows + (i + 0.5) * PITCH
        v = hum[code]
        codes[code] = ax.text(cols["code"], y, code, ha="left", va="center_baseline",
                              fontsize=SMALL, color=NUM_INK)
        if code in GATED:
            daggers[code] = ax.text(dag_x[code], y, DAGGER, ha="left",
                                    va="center_baseline", fontsize=GATE_PT,
                                    color=NUM_INK)
        labels[code] = ax.text(cols["label"], y, short[code], ha="left",
                               va="center_baseline", fontsize=SMALL, color=NUM_INK)
        # The count is the coverage the design spec calls mandatory, so it prints at the
        # data weight, not at the chrome weight it carried through round 12.
        counts[code] = ax.text(cols["n"], y, str(v["n"]), ha="right",
                               va="center_baseline", fontsize=SMALL, color=NUM_INK)
    return labels, counts, daggers, codes


def draw_band(ax, x0, y0, w, h, ref, x_plot, w_plot):
    """The overall rate's own 95% interval, on the CANVAS, over the row tints.

    The overall rate is a bootstrap estimate, not a constant. Round 7 drew only its point
    estimate, so a row whose cap stopped 0.006 short of it read as "below the overall rate"
    with no way to see how little that was.

    It is drawn on the canvas rather than in the plot axes so that it can sit over the row
    tints and under every data mark; and it stops exactly at the plot box, top and bottom.
    Round 9 ran it 0.12 of a pitch past the top to carry a label beside it, and the dashed
    line 0.7 mm past the band on top of that, which at print read as a range dash between
    the two numbers above.
    """
    lo, hi = (x_of(v, x_plot, w_plot) for v in ref["ci"])
    ax.add_patch(mpatches.Rectangle((lo, y0), hi - lo, h, facecolor=BAND,
                                    edgecolor="none", zorder=0))
    return lo, hi


def coincident_rows(order, hum, ref, w_plot, tol=0.5 / 25.4):
    """Rows whose cap or dot lands within *tol* inches of the dashed reference.

    Round 11 broke the dashed line at each of these. The break was 1.52 mm in a line whose
    own gaps are 0.42 mm, so it read as one missing dash and encoded nothing a reader could
    decode, and BIO-2's cap abutted it anyway. Nothing is drawn from this now: the interval
    draws above the reference, so a cap prints over the line, and the legend states the
    three coincidences as numbers. The function stays because the legend's sentence is
    generated from it and must not drift from the marks.
    """
    per_unit = w_plot / (X_HI - X_LO)
    rows = []
    for i, code in enumerate(order):
        v = hum[code]
        near = min(abs(x - ref["judged"]) * per_unit
                   for x in (v["ci"][0], v["ci"][1], v["judged"]))
        if near < tol:
            rows.append((i, code, near))
    return rows


def draw_reference(ax, ref):
    """The dashed reference: ONE line, carrying its value in the head above it (R3).

    The dash pattern is divided by the line width before it is passed, because matplotlib
    multiplies it back; `check_dash_render` measures the result on a raster.
    """
    return ax.plot([ref["judged"]] * 2, [-0.5, 14.5], color=REF_INK, lw=REF_LW,
                   ls=(0, REF_DASH), zorder=1, dash_capstyle="butt")[0]


def draw_plot(fig, x0, y0, w, order, hum, n_max, low, ref):
    """The dot plot: reference line, interval and dot. The band is on the canvas."""
    ax = ax_at(fig, x0, y0, w, 15 * PITCH)
    ax.set_xlim(X_LO, X_HI)
    ax.set_ylim(14.5, -0.5)
    ax.set_facecolor("none")

    line = draw_reference(ax, ref)

    for i, code in enumerate(order):
        v = hum[code]
        hit = code in low
        interval(ax, v["ci"][0], v["ci"][1], v["judged"], i, LOW_CI if hit else PLAIN_CI)
        dot(ax, v["judged"], i, dot_diam(v["n"], n_max), LOW if hit else PLAIN)

    ax.set_xticks(list(XTICKS))
    ax.set_xticklabels([f"{t:.1f}" for t in XTICKS])
    tidy(ax, keep=("bottom",))
    # A tick label is a value a reader reads off the panel, so it prints at the data weight.
    # THE TICK MARKS ARE NOT (round-13 review 6). `colors=` sets both, and round 13 used it,
    # so the four marks printed at 72% ink on a rule at 25%: the scale's own baseline
    # carried a quarter of the ink of the ticks that punctuate it. The mark is part of the
    # rule and takes the rule's ink; only the digits are a value.
    ax.tick_params(axis="x", color=SPINE_INK, labelcolor=NUM_INK)
    ax.spines["bottom"].set_color(SPINE_INK)
    ax.spines["bottom"].set_linewidth(SPINE_LW)
    # THE RULE STARTS AT THE SCALE MINIMUM (round-13 review 5). Round 13 drew it from
    # XTICKS[0] = 0.40, which put BIO-5's lower cap 0.42 mm from the rule's own terminus:
    # at 170 mm the bottom interval appeared to run off the end of the scale, which is the
    # look of a clipped bar. Nothing is clipped -- the value is 0.4034 and the scale reaches
    # 0.38 -- so the rule is drawn to where the scale actually starts and 0.40 stays the
    # first label. 3.1 mm of unlabelled rule at the left end is ordinary, and it puts
    # 3.6 mm of visible rule left of the lowest cap in the panel.
    ax.spines["bottom"].set_bounds(X_LO, XTICKS[-1])
    return ax, line


# --------------------------------------------------------------------------------------
# Checks against the RENDERED figure, not against the constants that were meant to make it.
# --------------------------------------------------------------------------------------

def check_type_floor(fig):
    """R9: nothing a reader must read falls below 5 pt."""
    bad = [t for t in fig.findobj(mtext.Text)
           if t.get_text().strip() and t.get_fontsize() < 5]
    assert not bad, f"{len(bad)} text objects below 5 pt"


def check_drawn_axis_name(fig):
    """Exactly one drawn string says which axis the bootstrap resamples.

    Round 7 asserted the method wording against `LEGEND`, which the panel never draws,
    while the string it DID draw said "human panel of 5 reviewers (95% CI)" and so handed
    the interval to reviewer-to-reviewer variation. This walks the figure's own text, so
    the guard cannot come apart from the drawing again.
    """
    drawn = [t.get_text() for t in fig.findobj(mtext.Text) if t.get_text().strip()]
    assert X_NAME in drawn, f"the axis name is not drawn: {X_NAME!r}"
    # The marks head also names the 34 traces, because 170 is 34 x 5 and review 6 asked for
    # the relation. What must stay unique is the string that says what the bootstrap
    # RESAMPLES; the head says what a mark is.
    carriers = [s for s in drawn if "resample" in s]
    assert carriers == [CI_KEY], (
        f"{len(carriers)} drawn strings name the resampled axis ({carriers}); exactly one "
        "must, and it must be the interval key")
    assert f"{TRACES} traces" in CI_KEY and f"{TRACES} traces" in HEAD_N_TAIL, (
        "the interval key and the marks head no longer name the same 34 traces; the panel "
        "then prints two sample sizes with no relation between them")
    assert f"the {TRACES} traces" in LEGEND, (
        "the legend no longer names the axis the drawn key names; the two must agree")
    # The ban is on putting the reviewer count against the INTERVAL, which is what hands a
    # trace-only bootstrap to reviewer-to-reviewer variation. Round 9 banned the count from
    # every drawn string, which also banned the one place it would help: the marks column's
    # head, where 170 arrives as 34 x 5 and nothing else in the panel says so.
    for s in (CI_KEY, X_NAME):
        assert "panel of" not in s and f"{REVIEWERS} reviewers" not in s, (
            f"a drawn string puts the reviewer count against the interval: {s!r}. The "
            "bootstrap holds the reviewers fixed; the count is caption material")
    return CI_KEY


def check_counts_drawn(counts, hum, order, x_n):
    """The judged-n the design spec calls mandatory is drawn, in its column, per item.

    Spec, Panel c, lines 97-99: judged-n printed at the right, 6 pt grey, AND encoded in
    dot size. Round 7 dropped the column and left only the dot, which cannot separate
    n=168 from n=155. Checked against the TEXT OBJECTS the row builder made, and against
    their x, so a count that survives only in the size key does not satisfy it.
    """
    assert set(counts) == set(order), "a row is missing its count"
    for code in order:
        t = counts[code]
        assert t.get_text() == str(hum[code]["n"]), (
            f"{code}'s drawn count {t.get_text()!r} is not its judged-n {hum[code]['n']}")
        assert abs(t.get_position()[0] - x_n) < 1e-9 and t.get_ha() == "right", (
            f"{code}'s count is not right-aligned in the marks column")
        assert t.get_fontsize() == SMALL, f"{code}'s count is not set at {SMALL} pt"
    return len(order)


def check_axis_name_clearance(fig, ax, name):
    """MEASURE the white between the tick labels and the axis name (round-7 review 4).

    They cleared by 2 px at 300 dpi, 0.17 mm, so the two lines of 6 pt grey read as one
    block and the slash in the axis name ran up into the "0.6" above it. Band heights are
    not evidence that the gap exists; the rendered boxes are.
    """
    fig.canvas.draw()
    ticks = [t.get_window_extent() for t in ax.get_xticklabels() if t.get_text().strip()]
    assert ticks, "the axis has no tick labels to measure against"
    tick_bottom = min(b.y0 for b in ticks)
    name_top = name.get_window_extent().y1
    gap = (tick_bottom - name_top) / fig.dpi
    assert gap > MIN_LABEL_CLEAR, (
        f"the axis name clears the tick labels by {gap * 25.4:.2f} mm; raise BANDS['axis'] "
        f"until it clears {MIN_LABEL_CLEAR * 25.4:.2f} mm")
    return gap


def check_key_line_blocks(fig, blocks, name):
    """The key line carries ONE key and the axis name, and they may not read as a series.

    Round 11 set four 6 pt blocks in one ink on this baseline, so the only cue that said
    which one was the axis name was a gap 2.2x the others. The line carries one key now,
    and the axis name must clear it by more than KEY_NAME_GAP.
    """
    fig.canvas.draw()
    assert len(blocks) == 1, (
        f"the key line carries {len(blocks)} keys ({[b.get_text() for b in blocks]}); it "
        "carries the interval specimen and nothing else, so the axis name cannot read as "
        "another key")
    nb = name.get_window_extent()
    before = min((nb.x0 - b.get_window_extent().x1) / fig.dpi for b in blocks
                 if b.get_window_extent().x1 < nb.x0)
    assert before > KEY_NAME_GAP, (
        f"the axis name sits {before * 25.4:.1f} mm from the key beside it; under "
        f"{KEY_NAME_GAP * 25.4:.1f} mm the two read as a series")
    return before


def check_row_spacing(fig, texts, order, min_pt=MIN_ROW_WHITE_PT):
    """MEASURE the white between adjacent row labels (round-7 review 8).

    Round 7 set fifteen 6 pt lines at a 0.106 in pitch, which left 0.42 mm between a
    descender and the ascender below it, and the list read as one block.
    """
    fig.canvas.draw()
    boxes = [texts[c].get_window_extent() for c in order]
    gaps = [(a.y0 - b.y1) / fig.dpi * 72 for a, b in zip(boxes, boxes[1:])]
    assert min(gaps) > min_pt, (
        f"two row labels leave {min(gaps):.2f} pt of white ({min(gaps) / 72 * 25.4:.2f} mm); "
        "raise PITCH")
    return min(gaps)


def check_keys_clear_plot(fig, marks, texts, x_plot, x_right):
    """Nothing on the key line may enter the plot's horizontal span (reviews 5 and 7-5).

    Round 7 drew two specimen dots at pass rate 0.384 and 0.413 on the scale directly above
    them. Round 9 then asserted the whole key BLOCK, which forced the line to end at the
    plot's left edge, so round 10 relaxed the guard to the specimen MARKS and the words ran
    on under the box -- "† applies only sometimes" ended 2.4 mm inside it, right under the
    0.4 tick, and "dot area = marks judged" ran under the axis between 0.52 and 0.67. A
    word under a tick reads as annotating that value, so the words are measured too.
    """
    fig.canvas.draw()
    for name, x in marks:
        assert x < x_plot - 0.10, (
            f"the {name} reaches {x:.2f} in against a plot box starting at {x_plot:.2f} in; "
            "a key mark inside the data's own span reads as data")
    for t in texts:
        x1 = t.get_window_extent().x1 / fig.dpi
        assert x1 < x_plot, (
            f"the key {t.get_text()!r} ends {(x1 - x_plot) * 25.4:.1f} mm inside the plot "
            f"box at {x_plot * 25.4:.1f} mm; under the axis it reads as annotating a value")
        assert t.get_window_extent().x1 / fig.dpi < x_right, (
            f"the key {t.get_text()!r} runs past the right margin")
    return x_plot - max([x for _, x in marks]
                        + [t.get_window_extent().x1 / fig.dpi for t in texts])


def check_heads_over_own_column(fig, heads, cols, labels, order, tol=0.030):
    """No drawn head may start on a column it does not head (round-8 review 1, blocker).

    The blocker was a header cell set at the code column's left edge whose specimen mark
    sat 4 mm away, so the strong table cue -- a shared left edge with fifteen codes --
    beat the weak key cue and the head read as naming the item column. The guard is
    geometric and measures the RENDERED ink, because the defect was geometric: a head's
    ink may not begin within *tol* inches of any column anchor that is not its own.

    The dot-area key left this line in round 14 and `check_size_key` carries the same guard
    for it. Round 12 placed it between the code anchor and the label anchor, where it
    cleared both by the letter of this guard and still opened over the item names, because
    28.9 mm of 6 pt grey starting 5.7 mm before a column IS that column's head to a reader.

    `n` may not reach back over the item labels either. Round 11 allowed 7 mm of reach-back
    and used 5.1 mm of it, so the marks head opened over the label column.
    """
    fig.canvas.draw()
    for name, t in heads.items():
        x0 = t.get_window_extent().x0 / fig.dpi
        for col, x in cols.items():
            if col == name:
                continue
            assert abs(x0 - x) > tol, (
                f"the head {t.get_text()!r} starts at {x0 * 25.4:.2f} mm, on the "
                f"{col!r} column at {x * 25.4:.2f} mm, which it does not head; a reader "
                "reads a shared left edge as a column head")
    label_end = max(labels[c].get_window_extent().x1 for c in order) / fig.dpi
    over = heads["n"].get_window_extent().x0 / fig.dpi - label_end
    assert over > 0.02, (
        f"the marks head opens {-over * 25.4:.1f} mm left of where the longest item label "
        "ends, so it reads as heading the labels; shorten HEAD_N")
    return over


def check_head_lines_clear(fig, heads, title, min_v=0.047, min_h=0.10):
    """The head must clear the title, vertically where they overlap and otherwise sideways.

    Round 9's reference head cleared the title's ink by 0.34 mm and read as the title's
    second line. Round 9's own guard measured only the horizontal gap and so could not see
    it: it skipped any pair that did not overlap horizontally, which is every pair that
    needs the vertical measurement. Both are measured here, on the rendered ink.
    """
    fig.canvas.draw()
    t = title.get_window_extent()
    out = {}
    for name, h in heads.items():
        box = h.get_window_extent()
        overlap = not (box.x1 < t.x0 or box.x0 > t.x1)
        # Display coordinates grow upward, and the title sits above every head, so the
        # title's bottom minus the head's top is the white between the two blocks of ink.
        gap_v = (t.y0 - box.y1) / fig.dpi
        gap_h = (box.x0 / fig.dpi) - (t.x1 / fig.dpi)
        out[name] = (gap_v, gap_h)
        if overlap:
            assert gap_v > min_v, (
                f"the head {h.get_text()!r} clears the title's ink by {gap_v * 25.4:.2f} mm "
                f"under it; raise BANDS['title_gap'] until it clears {min_v * 25.4:.1f} mm")
        else:
            assert gap_h > min_h or gap_v > min_v, (
                f"the head {h.get_text()!r} ends {gap_h * 25.4:.1f} mm from the title on a "
                f"baseline {gap_v * 25.4:.2f} mm below it; the two read as one line")
    return out


def check_head_anchors(fig, heads, x_n, band, tol=0.030, min_gap=0.12):
    """EVERY head block is registered to a feature, not to the block before it (review 6).

    Round 12 set five blocks in one size and one grey, ranked only by the width of the gaps:
    5.84, 5.59, 12.02 and 3.90 mm. A reader who asks why "0.827" has left the sentence
    series gets one answer, that the space in front of it is twice the others, and a reader
    who does not measure gets none. The cure is not an equal gap; it is that no block is in
    a series at all. Each is asserted against the thing it names:

    * `n` ends on the marks column's right edge, to within *tol*;
    * `ref` ends GAP_HEAD before the lower bound, so the pair of bounds is what follows it;
    * `lo` and `hi` are checked on their own edges by `check_ref_heads`.

    The line ends on the pair. The dot-area key, which used to end it on the right margin,
    carries a denial from round 14 and no longer fits here; `check_size_key` holds it on the
    title's baseline instead.

    The gaps are still measured, but only against *min_gap*: two blocks may not run
    together. Their spread no longer has to mean anything, because nothing is ranked by it.
    """
    fig.canvas.draw()
    box = {k: (t.get_window_extent().x0 / fig.dpi, t.get_window_extent().x1 / fig.dpi)
           for k, t in heads.items()}
    off_n = abs(box["n"][0] + text_w([HEAD_N], SMALL) - x_n)
    assert off_n < tol, (
        f"the marks head's {HEAD_N!r} ends {off_n * 25.4:.2f} mm from the column's right "
        f"edge; it is registered to that column by that edge and by nothing else")
    off_ref = abs((band[0] - box["ref"][1]) - GAP_HEAD - text_w(["0.827"], SMALL) / 2)
    assert off_ref < tol, (
        f"the reference's sentence ends {off_ref * 25.4:.2f} mm off its anchor; it is "
        f"right-aligned {GAP_HEAD * 25.4:.1f} mm before the lower bound")
    assert "size" not in heads, (
        "the dot-area key is back on the head line. It carries the forest-plot denial now, "
        "which is 29.2 mm against the 18.8 mm this line has free right of the upper bound, "
        "and neither bound may move off its own band edge to make room")
    # The two bounds are ONE object: a pair set on the band's two edges, 3 mm apart because
    # the band is 8 mm wide. Their own separation is `check_ref_heads`' business. What this
    # measures is the white between the blocks a reader could run together.
    pair = (min(box["lo"][0], box["hi"][0]), max(box["lo"][1], box["hi"][1]))
    spans = sorted([box["n"], box["ref"], pair])
    gaps = [b[0] - a[1] for a, b in zip(spans, spans[1:])]
    assert min(gaps) > min_gap, (
        f"two head blocks come within {min(gaps) * 25.4:.1f} mm and read as one run")
    # The line ends on the pair: nothing may be set right of the upper bound, because a
    # block there is what round 13 put between the positional pair and the margin.
    assert max(b[1] for b in spans) <= pair[1] + 1e-9, (
        "a head block is set right of the band's upper bound; the line ends on the pair")
    return gaps, off_n, off_ref


def check_ref_heads(fig, heads, band, x_ref, tol=1.0 / 25.4, min_gap=GAP_HEAD - 0.02):
    """Each bound's drawn CENTRE must sit on its own band edge (round-10 review 2).

    Round 10 drew one right-aligned string: "0.854" landed 0.3 mm from the dashed line,
    which teaches reading the head by position, and then "0.827" and "0.879" printed
    17.1 mm right of the edges they name, over dots at a pass rate near 0.93. A reader who
    trusted that alignment read the band as 0.92 to 0.98, and the band is the one mark the
    title's claim rests on.

    So: each bound is measured against its OWN edge, the two may not touch each other, the
    pair must read as a pair rather than as two numbers in the sentence's series, and the
    sentence may not span the dashed line.

    *min_gap* is GAP_HEAD less the hinting slack. The sentence is now right-aligned ON that
    gap rather than left-aligned wherever the marks head left it, so the rendered distance
    lands within a fraction of a point of the setting and a floor set AT the setting fails
    on the rounding.
    """
    fig.canvas.draw()
    box = {k: (t.get_window_extent().x0 / fig.dpi, t.get_window_extent().x1 / fig.dpi)
           for k, t in heads.items()}
    lo, hi = box["lo"], box["hi"]
    for name, b, edge in (("lower", lo, band[0]), ("upper", hi, band[1])):
        off = abs((b[0] + b[1]) / 2 - edge)
        assert off < tol, (
            f"the {name} bound's centre is {off * 25.4:.2f} mm from the band edge it names; "
            f"a bound measured against the wrong edge names the wrong mark")
    pair = lo[0] - hi[1] if hi[1] < lo[0] else hi[0] - lo[1]
    assert pair > 0.03, f"the two bounds print {pair * 25.4:.2f} mm apart and run together"
    sent = box["ref"]
    assert sent[1] < lo[0] - min_gap, (
        f"the reference's sentence ends {(lo[0] - sent[1]) * 25.4:.1f} mm before the lower "
        f"bound; the three numbers then read as one series")
    assert lo[0] - sent[1] > pair, (
        f"the sentence sits {(lo[0] - sent[1]) * 25.4:.1f} mm from the bounds and the two "
        f"bounds sit {pair * 25.4:.1f} mm apart; the pair stops reading as a pair")
    assert not sent[0] < x_ref < sent[1], (
        f"the reference's sentence spans the dashed line at {x_ref * 25.4:.1f} mm, so one "
        "of its digits sits on the mark and teaches a reader to read the head by position")
    return box


def check_size_key(fig, key, title, heads, cols, x_right, upper_dots, tol=0.030):
    """The dot-area key DENIES the forest-plot reading, and stands over the dots.

    Round 13 drew "dot area = marks" at the right end of the head line. The round-13 review
    measured what that left standing: area is linear in the mark count inside a form where
    area means precision, and on these numbers the two run opposite, with BIO-5 drawing
    1.77x the area of BIO-6 on the wider interval. A positive mapping does not deny a
    convention, so the string has to carry the negative clause.

    Five things are asserted, because each one is a way the correction has failed before:

    * the denial is IN the string, not only in the legend;
    * the block ends on the right margin;
    * it spans the dots whose area it describes -- round 12 set it 51 mm from the nearest;
    * it heads no column of the table, by MIN_HEAD_OFF_COLUMN;
    * it clears the title's last glyph by GAP_SIZE_TITLE, so a reader does not take it as a
      second clause of the finding, and it clears the head line below it.
    """
    fig.canvas.draw()
    text = key.get_text()
    assert "not precision" in text, (
        f"the dot-area key reads {text!r} and does not deny the forest plot's reading. In "
        "this glyph set a bigger dot would mean a narrower interval; here BIO-5 draws the "
        "panel's widest interval on 113 marks and BIO-6 a narrower one on 64")
    box = (key.get_window_extent().x0 / fig.dpi, key.get_window_extent().x1 / fig.dpi)
    off = abs(box[1] - x_right)
    assert off < tol, f"the dot-area key ends {off * 25.4:.2f} mm off the right margin"
    lo_dot, hi_dot = min(upper_dots), max(upper_dots)
    assert box[0] < hi_dot and box[1] > lo_dot, (
        f"the dot-area key spans {box[0] * 25.4:.1f}-{box[1] * 25.4:.1f} mm and the dots it "
        f"names span {lo_dot * 25.4:.1f}-{hi_dot * 25.4:.1f} mm; a key for a glyph that "
        "stands nowhere near the glyph is what round 12 was told to stop doing")
    near = min((abs(box[0] - x), col) for col, x in cols.items())
    assert near[0] > MIN_HEAD_OFF_COLUMN, (
        f"the dot-area key starts {near[0] * 25.4:.1f} mm from the {near[1]!r} column; it "
        f"heads no column and must stay {MIN_HEAD_OFF_COLUMN * 25.4:.1f} mm clear of every "
        "anchor, or it reads as that column's head")
    tb = title.get_window_extent()
    after = box[0] - tb.x1 / fig.dpi
    assert after > GAP_SIZE_TITLE, (
        f"the dot-area key starts {after * 25.4:.1f} mm after the title on the title's own "
        f"baseline; under {GAP_SIZE_TITLE * 25.4:.1f} mm the two read as one line")
    # ITS LEFT EDGE MAY NOT SHARE A VERTICAL WITH ANY BLOCK ON THE HEAD LINE BELOW IT.
    # Round 14's first build put it 0.10 mm from the upper bound's left edge, one baseline
    # above it, and a shared left edge is the cue this panel spends a whole guard on: a
    # 29 mm key standing on a 4.7 mm number reads as that number's head, and "not precision"
    # then qualifies the band's bound instead of the dots. The key is registered to the
    # right margin and the bounds to their own band edges, so the only constant that can
    # separate them is TINT_OVERRUN, which moves the band.
    near = min(((abs(box[0] - e), f"{t.get_text()!r} {side}")
                for t in heads.values()
                for e, side in ((t.get_window_extent().x0 / fig.dpi, "left"),
                                (t.get_window_extent().x1 / fig.dpi, "right"))),
               key=lambda p: p[0])
    assert near[0] > 0.047, (
        f"the dot-area key's left edge is {near[0] * 25.4:.2f} mm from the {near[1]} edge "
        f"of a head block one baseline below it; a reader reads a shared vertical as a "
        "head over that block. Move the band with TINT_OVERRUN")
    # One baseline with the title, measured on the SET position rather than on the boxes:
    # the two strings are 8 pt and 6 pt, so their boxes carry different descents and a
    # shared box bottom would mean the baselines differ.
    assert abs(key.get_position()[1] - title.get_position()[1]) < 1e-9, (
        "the dot-area key is not on the title's baseline")
    # And it must stay out of the head line's own band. Display y grows UPWARD and the key
    # sits one line ABOVE the head, so the white between them is the key's box bottom minus
    # the highest head box top.
    gap_v = (key.get_window_extent().y0
             - max(h.get_window_extent().y1 for h in heads.values())) / fig.dpi
    assert gap_v > 0.040, (
        f"the dot-area key clears the head line below it by {gap_v * 25.4:.2f} mm")
    return box, after, gap_v


def check_bare_runs(fig, tints, labels, counts, order, hum, x_plot, w_plot):
    """The longest run of bare paper along a row, from its label to its OWN LOWER CAP.

    Round 11 stopped measuring at the plot box's left edge. The panel never draws that
    edge: the only ink at x_plot is the bottom spine's left terminus, 42.7 mm below the
    first row. So the guard reported 8.0 mm of bare paper while the reader of row 1
    crossed 91.6 mm of it. The run now ends where the row's first MARK is.

    The run is LONG on most rows and that is not the defect; the defect is crossing it with
    nothing to hold the line. Every row must therefore be covered end to end by its own
    tint, and a row that is not must be a stripe of paper between two rows that are, which
    `check_row_tracking` asserts on the same tints. MAX_BARE_RUN applies to what is left:
    the run a row carries OUTSIDE the ink that holds it.

    Returns the worst raw run, and the worst run outside the holding ink.
    """
    fig.canvas.draw()
    worst, worst_open = ("", 0.0), ("", 0.0)
    for i, code in enumerate(order):
        cap = x_of(hum[code]["ci"][0], x_plot, w_plot)
        box = [(t.get_window_extent().x0 / fig.dpi, t.get_window_extent().x1 / fig.dpi)
               for t in (labels[code], counts[code])]
        marks = sorted(box + [(cap, cap)])
        reach, run = marks[0][1], 0.0
        for a, b in marks[1:]:
            run = max(run, a - reach)
            reach = max(reach, b)
        if run > worst[1]:
            worst = (code, run)
        # What holds this row: its own tint, or the two tints it sits between. Either way
        # the holding ink runs the full width, so the run OUTSIDE it is what is left of the
        # label's own overhang -- which is what MAX_BARE_RUN was always meant to bound.
        hold = tints.get(i) or tints.get(i - 1) or tints.get(i + 1)
        assert hold is not None, (
            f"{code} has no tint of its own and no tinted row beside it; the row is "
            "crossed with nothing to hold the line")
        x0, x1 = hold
        assert x0 <= marks[0][0] and x1 >= cap, (
            f"the ink holding {code} runs {x0 * 25.4:.1f}-{x1 * 25.4:.1f} mm and does not "
            f"cover the row from its label at {marks[0][0] * 25.4:.1f} mm to its lower cap "
            f"at {cap * 25.4:.1f} mm")
        open_run = max(0.0, x0 - marks[0][0], cap - x1)
        if open_run > worst_open[1]:
            worst_open = (code, open_run)
    assert worst_open[1] < MAX_BARE_RUN, (
        f"{worst_open[0]} runs {worst_open[1] * 25.4:.1f} mm past the ink that holds its "
        f"row, over the {MAX_BARE_RUN * 25.4:.1f} mm a reader tracks at a "
        f"{PITCH * 25.4:.2f} mm pitch")
    return worst, worst_open


def check_row_tracking(tints, n_rows, x_left, x_right):
    """Every row is held along its whole length, by its own tint or by its neighbours'.

    This is the structural statement the zebra tint makes, and it is the one round 11 could
    not make with a leader: no two adjacent rows may be bare, because a bare row is read as
    the stripe between two tinted ones, and a bare row with a bare neighbour has no such
    boundary. The first and last rows are the ones a drift in TINT_FIRST would break, so
    they are asserted by name.
    """
    bare = [i for i in range(n_rows) if i not in tints]
    runs = [(a, b) for a, b in zip(bare, bare[1:]) if b - a == 1]
    assert not runs, (
        f"rows {runs} are adjacent and both bare; a bare row is tracked as the stripe "
        "between two tinted ones and needs a tinted row above and below it")
    assert 0 in tints and n_rows - 1 in tints, (
        f"the tint starts at row {min(tints)} and ends at row {max(tints)}; the first and "
        "last rows have only one neighbour, so they must carry it themselves")
    for i, (x0, x1) in tints.items():
        assert x0 <= x_left and x1 >= x_right, (
            f"row {i}'s tint spans {x0 * 25.4:.1f}-{x1 * 25.4:.1f} mm, short of the "
            f"{x_left * 25.4:.1f}-{x_right * 25.4:.1f} mm the row occupies")
    return len(tints), len(bare)


def check_head_separation(y_head_lo, y_row0, factor=1.4):
    """The head line must not read as a sixteenth row (round-8 review 8).

    Round 8 left 3.54 mm between the head baseline and the first row's, against a 2.95 mm
    pitch: 0.59 mm more air than a data row.
    """
    gap = y_row0 - y_head_lo
    assert gap > factor * PITCH, (
        f"the head clears the first row by {gap * 25.4:.2f} mm, {gap / PITCH:.2f} x the "
        f"{PITCH * 25.4:.2f} mm pitch; raise BANDS['head_gap'] until it beats {factor}x")
    return gap


def check_ceiling_once(fig, x_n, max_reach=0.60):
    """The ceiling is stated once, beside the column it describes (round-8 review 4).

    A mark is one reviewer on one trace, so 168 is not a sample size. Round 8 printed the
    structure only on the bottom key line, 73 mm diagonally from the column head it
    explained, and a reader took the count as an n.
    """
    fig.canvas.draw()
    carriers = [t for t in fig.findobj(mtext.Text) if str(CEILING) in t.get_text()]
    assert len(carriers) == 1, (
        f"{len(carriers)} drawn strings carry the ceiling {CEILING} "
        f"({[t.get_text() for t in carriers]}); it must be stated once")
    box = carriers[0].get_window_extent()
    reach = x_n - box.x0 / fig.dpi
    assert 0 < reach < max_reach, (
        f"the ceiling is {reach * 25.4:.1f} mm from the marks column's right edge; it "
        "must be set against the column it describes")
    return reach


def check_daggers(fig, daggers, x_code, x_lab, specimen):
    """The dagger marks the six conditional items, and stays with the code it flags.

    It is the mark panel b already uses for this property, so the figure must not drift
    into drawing it on a row that is not gated or onto the head line. It is set GAP_DAG
    after EACH code rather than in a shared column: round 11's column was sized on the
    widest code and left a BIO dagger 2.0 mm from its own code, where it reads as a mark of
    its own rather than as a flag on that code.

    Nothing else in the panel may carry the character. Round 11 keyed it on the bottom
    line; the title directly above the table already says "all three apply only sometimes"
    and the legend carries the full sentence, so a second drawn string would be a third
    statement of one property.
    """
    fig.canvas.draw()
    assert set(daggers) == set(GATED), (
        f"the dagger is drawn on {sorted(daggers)} against gated {sorted(GATED)}")
    drawn = [t for t in fig.findobj(mtext.Text)
             if t.get_text().strip() == DAGGER and t is not specimen]
    assert len(drawn) == len(GATED), (
        f"{len(drawn)} bare daggers are drawn outside the key; exactly {len(GATED)} rows "
        "are conditional")
    gaps = {}
    for code, t in daggers.items():
        gap = t.get_position()[0] - (x_code + text_w([code], SMALL))
        gaps[code] = gap
        assert abs(gap - GAP_DAG) < 1e-9, (
            f"{code}'s dagger sits {gap * 25.4:.2f} mm after its code, not the "
            f"{GAP_DAG * 25.4:.2f} mm every other dagger sits at")
        assert t.get_window_extent().x1 / fig.dpi < x_lab, (
            f"{code}'s dagger reaches into the label column")
    other = [t.get_text() for t in fig.findobj(mtext.Text) if DAGGER in t.get_text()
             and t.get_text().strip() != DAGGER]
    assert not other, (
        f"the dagger is drawn inside a sentence, {other}; the mark is set on the rows and "
        "keyed by its own specimen, so a third use is a third statement of one property")
    return len(drawn), min(gaps.values()), max(gaps.values())


def check_gate_key(fig, key, daggers, x_plot, ticks):
    """THE SIX DAGGERS ARE KEYED, and the key stands under the column (review 1, blocker).

    Round 12 drew six daggers and keyed them nowhere, against a title whose only clause
    about the property names THREE. The key has to exist, it has to carry the count, it has
    to sit where a reader of a footnote call looks -- below the table -- and its specimen
    has to be the same mark in the same ink and the same column as the six on the rows, or
    it keys a different mark.
    """
    fig.canvas.draw()
    glyph, words = key
    assert glyph.get_text() == DAGGER and glyph.get_color() == NUM_INK, (
        "the key's specimen is not the dagger the rows carry, in the rows' own ink")
    assert glyph.get_fontsize() == GATE_PT, (
        f"the key's dagger is set at {glyph.get_fontsize()} pt against {GATE_PT} pt on the "
        "rows; a specimen that is not the mark's own size keys a different mark")
    full = DAGGER + " " + words.get_text()
    assert GATE_PHRASE in full, f"the key {full!r} dropped {GATE_PHRASE!r}"
    assert str(len(GATED)) in full, (
        f"the key {full!r} does not carry the count. The title says THREE items fall below "
        f"the band; {len(GATED)} daggers are drawn, and a key without the count leaves a "
        "reader to resolve six marks against the one number in sight")
    x_key = glyph.get_window_extent().x0 / fig.dpi
    near = min(abs(x_key - t.get_position()[0]) for t in daggers.values())
    assert near < 0.08, (
        f"the key's dagger is {near * 25.4:.1f} mm off the column the six are set in; it "
        "must stand under them")
    right = words.get_window_extent().x1 / fig.dpi
    assert right < x_plot - 0.10, (
        f"the key ends {(right - x_plot) * 25.4:.1f} mm inside the plot box; under the axis "
        "it reads as annotating a value")
    tick_left = min(b.x0 for b in ticks) / fig.dpi
    assert tick_left - right > 0.20, (
        f"the key ends {(tick_left - right) * 25.4:.1f} mm from the first tick label; on "
        "one baseline the two read as a series")
    # ONE baseline, measured. The key and the tick labels are both set at SMALL, so their
    # boxes carry the same descent and a shared box bottom is a shared baseline.
    off_base = abs(words.get_window_extent().y0 - min(b.y0 for b in ticks)) / fig.dpi
    assert off_base < 0.004, (
        f"the key's baseline sits {off_base * 25.4:.2f} mm off the tick labels'; the foot "
        "then reads as two lines that nearly line up")
    # Display y grows UPWARD, so the LAST row's dagger is the one with the smallest y0 and
    # the white under it is that y0 minus the key's own top. The key is on the tick labels'
    # baseline, so this gap is the axis band's and not the key's: what has to hold is that
    # the key reaches no further up into the table than the axis's own labels do, and that
    # what is left still reads as white rather than as a row pitch.
    low_row = min(t.get_window_extent().y0 for t in daggers.values()) / fig.dpi
    drop = low_row - words.get_window_extent().y1 / fig.dpi
    assert words.get_window_extent().y1 <= max(b.y1 for b in ticks) + 1, (
        "the key rises above the tick labels it shares a baseline with")
    assert drop > 0.4 * PITCH, (
        f"the key sits {drop * 25.4:.2f} mm under the last dagger against a "
        f"{PITCH * 25.4:.2f} mm pitch; it would read as a sixteenth row")
    return right, near, drop


#: The level above which a pixel inside a text box is BACKGROUND, not glyph. The row tint
#: renders at 240 and the reference band at 212, and a crop taken round a row label sits on
#: one or both, so a threshold set just under paper counts the stripe as ink and hands back
#: a median of 240 for every tinted row. Nothing the panel draws as type is lighter than
#: CHROME_INK at 110, so 200 separates glyph from ground with room on both sides.
INK_MAX = 200


def _ink(fig, box, pad=1):
    """Glyph pixels in a rendered text box: (count, median level, 10th percentile), 0-255.

    The guard this serves is about what a PRESS holds, so it measures the raster rather
    than the colour that was asked for: a 6 pt dagger in a Light face is two thin strokes,
    and antialiasing gives back a far lighter mark than the ink level names.

    The MEDIAN is the statistic the round-12 review quoted and it is reported, but it does
    not separate two ink levels at this size: a 6 pt string lays more edge pixels than core
    pixels, so a string set at level 35 renders a median of 90 to 140 and one set at level
    110 renders 148 to 160, and the two ranges touch. The 10th percentile is the darkest
    tenth of the glyph, which is its stroke core, and it separates the same two strings at
    70-90 against 141-142. Guards use the percentile; logs print both.
    """
    import numpy as np
    buf = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].mean(axis=2)
    h = buf.shape[0]
    x0, x1 = int(box.x0) - pad, int(box.x1) + pad + 1
    y0, y1 = h - int(box.y1) - pad, h - int(box.y0) + pad + 1
    crop = buf[max(0, y0):y1, max(0, x0):x1]
    ink = crop[crop < INK_MAX]
    if not ink.size:
        return 0, 255.0, 255.0
    return int(ink.size), float(np.median(ink)), float(np.percentile(ink, 10))


def check_gate_ink(fig, daggers, codes, max_median_gap=40.0):
    """The flag must print as heavily as the code it flags (review 1).

    Round 12 set the dagger at 6 pt and the round-12 render laid 88 ink pixels at a median
    of 188/255 against 398 pixels at a median of 107 for the "BIO-3" beside it: the mark
    that carries a property of six rows printed at about half the weight of its own row
    label, and a 0.9 pt-wide pair of strokes at 74% grey is the first ink an uncoated press
    loses. The dagger is drawn at GATE_PT. This measures the rendered medians and fails if
    the gap reopens.
    """
    fig.canvas.draw()
    out = {}
    for code, t in daggers.items():
        n_d, med_d, p_d = _ink(fig, t.get_window_extent())
        n_c, med_c, p_c = _ink(fig, codes[code].get_window_extent())
        out[code] = (n_d, med_d, p_d, med_c, p_c)
        assert n_d > 0, f"{code}'s dagger laid no ink at all"
        assert p_d - p_c < max_median_gap, (
            f"{code}'s dagger reaches {p_d:.0f}/255 in its darkest tenth against "
            f"{p_c:.0f} for {code} itself, {p_d - p_c:.0f} levels lighter; raise GATE_PT")
    return out


def check_text_ink(fig, nums, chrome):
    """Every number a reader uses prints at the data weight; only prose is grey (review 5).

    Round 12's split was by ROLE IN THE BUILD rather than by what the reader does with the
    string: the row labels were data and everything else was chrome, so the counts column
    the design spec calls mandatory and the four tick labels a reader reads a pass rate off
    printed 32 levels lighter than the words beside them. The split is now by use.
    """
    fig.canvas.draw()
    for t in nums:
        assert t.get_color() == NUM_INK, (
            f"{t.get_text()!r} is a value a reader reads off the panel and prints in the "
            f"chrome ink {t.get_color()}")
    for t in chrome:
        assert t.get_color() == CHROME_INK, (
            f"{t.get_text()!r} is apparatus and prints in the data ink {t.get_color()}")
    p_num = max(_ink(fig, t.get_window_extent())[2] for t in nums)
    p_chr = min(_ink(fig, t.get_window_extent())[2] for t in chrome)
    assert p_chr - p_num > 30, (
        f"the lightest value reaches {p_num:.0f}/255 in its darkest tenth and the darkest "
        f"apparatus {p_chr:.0f}; under 30 levels the two weights stop being two weights")
    return p_num, p_chr


def check_tint_overrun(fig, ax, tints, x_right, min_over=0.20):
    """The row tint must overrun the axis at BOTH ends (review 3).

    Round 12 ran the stripe to 165.61 mm and the axis rule to 165.69 mm, so the one
    vertical edge the stripe had inside the plot region sat on the axis maximum. A 2.96 mm
    grey rectangle on a row's own baseline, in a panel about rates, ending on 1.00, reads at
    a glance as a bar at 1.00 -- and it read that way worst on BIO-5, the row the title is
    about, where the black interval stops 44.8 mm earlier.

    A stripe that runs past the end of the scale cannot be a bar, because a bar cannot
    exceed its axis. This measures the rendered rule against the rendered stripe.
    """
    fig.canvas.draw()
    lo, hi = ax.spines["bottom"].get_bounds()
    rule = [ax.transData.transform((v, 0))[0] / fig.dpi for v in (lo, hi)]
    x0 = max(s[0] for s in tints.values())
    x1 = min(s[1] for s in tints.values())
    left, right = rule[0] - x0, x1 - rule[1]
    assert right > min_over, (
        f"the row tint ends {right * 25.4:.2f} mm past the axis maximum; under "
        f"{min_over * 25.4:.1f} mm the stripe's right edge reads as a bar's end")
    assert left > min_over, (
        f"the row tint starts only {left * 25.4:.2f} mm left of the axis origin")
    assert abs(x1 - x_right) < 0.01, "the row tint no longer ends on the right margin"
    return left, right


def check_rule(ax, hum, w_plot, min_clear=0.090):
    """THE RULE REACHES THE SCALE MINIMUM AND ITS TICKS CARRY THE RULE'S INK (reviews 5, 6).

    Two defects, one object. Round 13 drew the rule from XTICKS[0] = 0.40 to keep it between
    labelled positions, which put BIO-5's lower cap 0.42 mm from the terminus: at 170 mm the
    panel's bottom interval appears to run off the end of the scale, and a bar that runs off
    its scale is a CLIPPED bar. Nothing is clipped -- 0.4034 against a scale reaching 0.38.

    And `tick_params(colors=...)` sets the marks as well as the labels, so round 13's four
    tick marks printed at 72% ink hanging off a rule at 25%: the scale's own baseline
    carried a quarter of the ink of the ticks that punctuate it. A tick mark is part of the
    rule and prints in the rule's ink; only the digits are a value a reader reads.

    Returns (the visible rule left of the lowest cap, the lowest cap).
    """
    lo, hi = ax.spines["bottom"].get_bounds()
    assert abs(lo - X_LO) < 1e-9, (
        f"the rule starts at {lo:.3f} against a scale minimum of {X_LO:.3f}; a mark inside "
        "the scale but outside the rule reads as clipped")
    assert abs(hi - X_HI) < 1e-9, f"the rule stops at {hi:.3f}, short of the scale's {X_HI}"
    want = ax.spines["bottom"].get_edgecolor()
    for t in ax.xaxis.get_major_ticks():
        got = t.tick1line.get_color()
        assert mcolors.to_rgba(got) == mcolors.to_rgba(want), (
            f"a tick mark prints {got} against a rule at {want}; `colors=` on tick_params "
            "sets the marks as well as the labels, and the two must be one weight")
    cap = min(hum[c]["ci"][0] for c in ITEMS)
    clear = (cap - X_LO) * w_plot / (X_HI - X_LO)
    assert clear > min_clear, (
        f"the lowest cap sits {clear * 25.4:.2f} mm right of the rule's left terminus; "
        f"under {min_clear * 25.4:.1f} mm the interval reads as running off the scale")
    return clear, cap


def check_placed_height(fig, gap_rows, H):
    """Close the placed-height decision, or fail (review 6).

    The brief asks for about 53 mm and the panel builds at 62.0 mm. The floor is computed
    from the RENDERED type rather than claimed: squeeze PITCH until `check_row_spacing`'s
    white is exactly MIN_ROW_WHITE_PT and add the chrome bands. Below that floor, fifteen
    6 pt rows do not fit at any pitch, and placing the file in a smaller slot scales every
    6 pt string under this panel's own type rule.

    Returns (floor in mm, the point size each 6 pt string would print at in the slot).
    """
    squeeze = max(0.0, (gap_rows - MIN_ROW_WHITE_PT) / 72.0)       # inches of pitch to lose
    floor = H - 15 * squeeze
    assert PLACED_H_MM is not None, (
        "PLACED_H_MM is None, which is round 11's open author decision. Close it: either "
        f"the figure carries {H * 25.4:.1f} mm for this panel or rows move to the SI")
    placed = PLACED_H_MM / 25.4
    assert placed >= floor, (
        f"PLACED_H_MM is {PLACED_H_MM:.1f} mm against a floor of {floor * 25.4:.1f} mm; "
        f"fifteen {SMALL} pt rows do not fit that slot at any pitch, and the file would be "
        f"scaled to {SMALL * placed / H:.1f} pt. Accept the height or move rows to the SI")
    # The slot is stated to 0.1 mm and the height is a sum of nine band constants, so the
    # two agree to about a thousandth of a point. The tolerance is that rounding and
    # nothing else: a slot a reader would notice is a slot that scales the type.
    assert SMALL * placed / H >= SMALL - 0.02, (
        f"placing a {H * 25.4:.1f} mm panel in a {PLACED_H_MM:.1f} mm slot sets every "
        f"{SMALL} pt string at {SMALL * placed / H:.1f} pt")
    return floor * 25.4, SMALL * placed / H


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------

def check(hum, ref, order, low, short):
    """Everything the panel claims, asserted against the loaders before a mark is drawn."""
    assert len(order) == 15 == len(set(order))
    ov, (ov_lo, ov_hi) = ref["judged"], ref["ci"]

    # ---- the set the title names -------------------------------------------------------
    # The rule is about the whole 95% interval against the REFERENCE'S whole 95% interval.
    # Round 7 ran it against the point estimate, which let VER-1 in on a 0.0064 margin while
    # the other three cleared by 0.06 to 0.09.
    below = [c for c in ITEMS if hum[c]["ci"][1] < ov_lo]
    assert set(below) == set(low), f"below-band {sorted(below)} != low rows {sorted(low)}"
    assert len(low) == 3, f"the title says three items; the data now gives {len(low)}"
    assert set(low) == {"DEC-1", "BIO-6", "BIO-5"}, f"the low set drifted: {low}"
    assert all(c in GATED for c in low), (
        f"the title's 'all three apply only sometimes' is wrong: {sorted(low)} against "
        f"gated {sorted(GATED)}")
    assert low == order[-3:], f"the low rows {low} are not the bottom three {order[-3:]}"
    for token in ("Three items", "wholly below", "95% interval"):
        assert token in TITLE, f"the title no longer carries {token!r}"
    # ONE PHRASE for the property, in the title, in the dagger's key and in the legend.
    # Round 7's review 2 found one quantity under two names across two panels of one figure.
    assert GATE_PHRASE in TITLE, (
        f"the title {TITLE!r} dropped {GATE_PHRASE!r}, which is the phrase its key and "
        "panel b's group head both use")
    assert GATE_PHRASE in GATE_KEY and DAGGER in GATE_KEY, (
        f"the dagger's key {GATE_KEY!r} no longer glosses the mark with {GATE_PHRASE!r}")
    # The blocker was arithmetic, not vocabulary: six daggers are drawn and the only line
    # that touched the property named three. The key carries the six.
    assert str(len(GATED)) in GATE_KEY, (
        f"the key {GATE_KEY!r} does not say how many items carry the mark, and the title "
        f"directly above says 'Three'; {len(GATED)} daggers are drawn")
    assert "applies only when" in LEGEND_EXTRA, (
        "the legend no longer says what the dagger means")
    assert "VER-1" not in TITLE, (
        "the title names VER-1 again. Its interval ends 0.006 under the point estimate and "
        "INSIDE the reference band, so it cannot be bundled with the three that clear it")

    # ---- the near miss, which the band exists to show -----------------------------------
    near = min((c for c in ITEMS if c not in low), key=lambda c: hum[c]["ci"][1])
    assert near == "VER-1", f"the near miss is now {near}; the legend names VER-1"
    v = hum[near]
    assert v["ci"][1] < ov, f"{near}'s interval no longer ends below the point estimate"
    assert ov_lo < v["ci"][1] < ov_hi, (
        f"{near}'s upper bound {v['ci'][1]:.4f} is no longer inside the reference band "
        f"({ov_lo:.4f}, {ov_hi:.4f}); the panel's near-miss case has changed")
    assert near not in GATED, f"{near} is conditional; the legend calls it the near miss"
    # SEPARATION IN UNITS OF EACH ITEM'S OWN HALF-WIDTH. This is what distinguishes the
    # three from the near miss, and it is a property of the drawn interval rather than of
    # the page: the three clear the band by 0.49 to 0.73 of their own half-width, VER-1 by
    # 0.13 of its own. A margin in millimetres depends on how wide the panel happens to be.
    half = {c: (hum[c]["ci"][1] - hum[c]["ci"][0]) / 2 for c in ITEMS}
    sep = {c: (ov_lo - hum[c]["ci"][1]) / half[c] for c in low}
    assert min(sep.values()) > 0.40, (
        f"an item in the title's three clears the band by only {min(sep.values()):.2f} of "
        f"its own half-width: {sep}; it is now as borderline as the near miss")
    near_sep = (ov - v["ci"][1]) / half[near]
    assert near_sep < 0.20, (
        f"{near} now clears the point estimate by {near_sep:.2f} of its own half-width; it "
        "is no longer the near miss the legend calls it")
    # What the undrawn crossed bootstrap would do. It would carry VER-1 over the reference
    # AND carry all three low items into the band, so the caveat is not VER-1's alone and
    # the legend may not imply that it is.
    crossed = {c: hum[c]["judged"] + CROSSED_FACTOR * half[c] for c in ITEMS}
    assert crossed[near] > ov, (
        f"at {CROSSED_FACTOR}x width {near}'s bound reaches {crossed[near]:.3f}, which no "
        "longer crosses the reference; the legend's caveat is stale")
    reached = [c for c in low if crossed[c] > ov_lo]
    assert reached == low, (
        f"at {CROSSED_FACTOR}x width only {reached} of the title's three reach the band; "
        "the legend says all three do")
    assert "and the three" in LEGEND_EXTRA, (
        "the legend states the crossed-bootstrap caveat for VER-1 only. At that width the "
        "title's three reach the band as well, and a caveat attached to the weakest case "
        "alone reads as though the others were robust to it")
    off = [c for c in ITEMS if not hum[c]["ci"][0] <= hum[c]["judged"] <= hum[c]["ci"][1]]
    assert not off, f"point estimate outside its own interval: {off}"

    # ---- the reference ------------------------------------------------------------------
    assert ov_lo < ov < ov_hi, f"the overall rate is outside its own interval: {ref}"
    assert round(ov, 3) == 0.854, f"the overall judged rate is {ov:.4f}, not 0.854"
    assert "4,000" in LEGEND, (
        "the panel draws the overall rate's interval and the footer no longer names its "
        "resample count; the stored method block gives one count for three statistics")
    # The reference is sum(yes) / sum(n) over the fifteen rows it is used to judge, so the
    # three low rows sit inside the band they are measured against and a low-n row is
    # down-weighted in its own reference. The drawing has to say so (round-8 review 3).
    assert "pooled" in ref_text(ref) and f"{len(ITEMS)} items" in ref_text(ref), (
        f"the reference's head {ref_text(ref)!r} no longer says it is pooled over the "
        "rows; a reader will take the band for an external benchmark")
    # The sentence holds the point estimate and NOTHING else, because each bound is drawn at
    # its own band edge where its position is its meaning. A bound inside the sentence would
    # print where the sentence happens to sit, which is what round 10 did: 17.1 mm right of
    # the edge it named, over dots at a pass rate near 0.93.
    head = ref_text(ref)
    assert f"{ov:.3f}" in head, f"the reference's head {head!r} dropped the point estimate"
    for bound in (ov_lo, ov_hi):
        assert f"{bound:.3f}" not in head, (
            f"the reference's head {head!r} carries the bound {bound:.3f} again; it is "
            "drawn at its own band edge and may not also print where the sentence sits")
    assert REF_BOUND.format(v=ov_lo) != REF_BOUND.format(v=ov_hi), (
        "the two bounds print the same string at three decimals")
    # The head's sentence no longer ends "; 95% CI". The TITLE names the band one baseline
    # above it, so the clause restated what the reader had just read and cost 7.3 mm the
    # head line needed. If the title ever stops saying it, nothing does.
    assert "95% interval" in TITLE and "95% CI" not in ref_text(ref), (
        f"the title {TITLE!r} no longer names the band as a 95% interval, and the "
        f"reference's head {ref_text(ref)!r} gave that clause up on the strength of it")
    assert "pooled over" in LEGEND_EXTRA and "external benchmark" in LEGEND_EXTRA, (
        "the legend no longer says the reference is the plotted rows pooled")

    # ---- the ceiling the size key prints ------------------------------------------------
    for code in ITEMS:
        v = hum[code]
        total = v["n"] + v["na_item"] + v["na_agent"] + v["abstain"]
        assert total == CEILING, (
            f"{code} carries {total} marks, not {CEILING}; the size key's ceiling is wrong")
    assert CEILING == TRACES * REVIEWERS
    assert str(CEILING) in HEAD_N + HEAD_N_TAIL, (
        "the marks column's head no longer carries the ceiling")
    assert HEAD_N == "marks" and "marks" in SIZE_KEY, (
        f"the column head {HEAD_N!r} and the size correction {SIZE_KEY!r} name one "
        "quantity two ways; panel b heads it 'marks of 170'")
    # The ceiling is 34 x 5 and the panel has to say so, or a reader takes the 167 marks
    # behind BIO-3 for 167 independent observations and overstates the sample by five.
    # The five are named HUMAN: the SI figure sets these reviewers against ten simulated
    # personas on the same fifteen items, so an unqualified "5 reviewers" in the panel that
    # carries the headline pass rate leaves the reader to guess which five.
    assert f"{TRACES} traces" in HEAD_N_TAIL, (
        f"the marks head's tail {HEAD_N_TAIL!r} no longer says what {CEILING} is made of")
    assert f"{REVIEWERS} human reviewers" in HEAD_N_TAIL, (
        f"the marks head's tail {HEAD_N_TAIL!r} no longer says the reviewers are human, in "
        "a paper whose SI figure compares them with simulated personas")
    # Dot area is linear in judged-n, which is the honest encoding for a count, but the
    # panel borrows the forest-plot form, where area means weight or precision, and in these
    # data the two run OPPOSITE on the rows the panel argues about: BIO-5 draws the widest
    # interval in the panel on 113 marks and BIO-6 a narrower one on 64, so a reader using
    # forest-plot habits reads BIO-5 as the better-measured of the two. The denial has to be
    # IN the panel, beside the column whose digits the area draws; rounds 10 and 11 put it in
    # the legend and on the bottom key line and the review came back both times.
    # Round 12 put the denial over the item-label column, 51 mm from the nearest dot;
    # round 13 kept the position and dropped the denial, which left a positive mapping that
    # a reader can hold alongside the convention instead of in place of it. Round 14 keeps
    # BOTH, by moving the block to the title's baseline, where 44.1 mm of free paper sits
    # after the title's last glyph and the block still stands over the twelve upper dots.
    assert "dot area" in SIZE_KEY and "marks" in SIZE_KEY, (
        f"the dot-area key {SIZE_KEY!r} no longer maps the glyph onto the column")
    assert "not precision" in SIZE_KEY, (
        f"the denial left {SIZE_KEY!r}. The mapping alone does not displace the forest "
        "plot's rule, and these data invert it on the two rows the title is about")
    assert "NOT the weight or precision" in LEGEND_EXTRA, (
        "the legend dropped the forest-plot caveat, which the drawn key states in four "
        "words and the legend states with the numbers behind it")
    widest = max(ITEMS, key=lambda c: hum[c]["ci"][1] - hum[c]["ci"][0])
    assert any(hum[c]["n"] < hum[widest]["n"] and
               hum[c]["ci"][1] - hum[c]["ci"][0] < hum[widest]["ci"][1] - hum[widest]["ci"][0]
               for c in ITEMS), (
        "coverage and interval width no longer disagree anywhere in these data; if dot area "
        "and precision now agree, the correction is costing ink for nothing")

    # ---- the gating finding, which the dagger exists for --------------------------------
    always_min = min(hum[c]["ac1"] for c in ITEMS if c not in GATED)
    assert max(hum[c]["ac1"] for c in low) < always_min, (
        "a low conditional item now agrees better than the worst unconditional one; "
        "the dagger no longer carries the caveat and panel b must be re-read")
    # The tick says "applies only sometimes" and NOTHING about how much of a row is
    # missing: the nine unconditional items lose 96 of their 1,530 possible marks, and
    # DEC-4's 87 includes 34 abstentions, a different kind of missingness. Assert the
    # overlap exists, so the head can never be re-worded into a clean binary again.
    lost_always = sum(CEILING - hum[c]["n"] for c in ITEMS if c not in GATED)
    assert lost_always > 0, ("no unconditional item loses a mark; the dagger could now "
                             "be keyed as the only cause of a small dot")
    assert hum["DEC-4"]["abstain"] > 0, "DEC-4 no longer carries abstentions"
    # BIO-6's denominator IS BIO-5's yes set. The panel no longer draws that nesting;
    # the legend states it, so the assertion stays here.
    src, dst = GATE_DEPENDENCY
    assert (src, dst) == ("BIO-5", "BIO-6") and dst in GATED
    assert abs(hum[dst]["n"] - hum[src]["yes"]) <= 1, (
        f"n({dst}) = {hum[dst]['n']} no longer tracks yes({src}) = {hum[src]['yes']}; "
        "the sentence in LEGEND_EXTRA is not what the marks show")
    assert hum[dst]["n"] == min(hum[c]["n"] for c in ITEMS), (
        f"{dst} is no longer the least-covered item; the legend explains its count as the "
        "fewest and must be re-read")
    for word in ("inferred", "marks"):
        assert word in GATING_CAVEAT, f"the legend's {word!r} is not in GATING_CAVEAT"
    assert GATING_CAVEAT in LEGEND_EXTRA.format(
        ov=0, ov_lo=0, ov_hi=0, near="", near_hi=0, near_crossed=0, n_lo=0, n_max=0,
        sep_lo=0, sep_hi=0, coincide=""), (
        "the inference caveat left the legend, and the panel no longer keys the dagger at "
        "all, so it would be stated nowhere")

    # ---- the axis -----------------------------------------------------------------------
    steps = {round(b - a, 6) for a, b in zip(XTICKS, XTICKS[1:])}
    assert steps == {XSTEP}, f"the tick spacing is not uniform: {sorted(steps)}"
    assert X_LO < XTICKS[0] and XTICKS[-1] <= X_HI, "a tick falls outside the axis"
    margin = min(hum[c]["ci"][0] for c in ITEMS) - X_LO
    assert margin > 0.02, f"the lowest cap sits {margin:.4f} from the rule's left terminus"
    assert max(hum[c]["ci"][1] for c in ITEMS) <= XTICKS[-1], "an upper cap falls off the rule"
    # Why the axis is not broken: the two clusters overlap, so there is no gap to break at.
    assert hum["DEC-1"]["ci"][1] > hum["VER-1"]["ci"][0], \
        "the clusters no longer overlap; a broken axis is now possible, revisit review 2"

    # ---- the method sentence -------------------------------------------------------------
    assert LEGEND.startswith(SPEC_HEAD), (
        f"the legend no longer opens with the design spec's sentence:\n{LEGEND}")
    assert SPEC_SEED in LEGEND and PASS_DEF in LEGEND, "the legend dropped a spec fragment"
    assert "AC1" in CI_FOOTER and "AC1" not in LEGEND, (
        "fig2data.CI_FOOTER names AC1's resample count; this panel draws no AC1 interval, "
        "so its own footer must not carry it")
    # The design spec (Panel c, "Denominator") states the denominator ONCE, in the footer.
    # Round 9 spent eight tokens on it at the axis as well, 32 mm of panel chrome doing the
    # legend's work.
    assert X_NAME.startswith("judged") and PASS_DEF not in X_NAME, (
        f"the axis name {X_NAME!r} carries the denominator again; the spec states it once, "
        "in the footer")
    assert PASS_DEF in LEGEND, "the legend dropped the denominator the axis name gave up"
    assert f"{CROSSED_FACTOR:.1f}x" in LEGEND_EXTRA, (
        "the legend no longer states that the drawn interval is the narrower one")

    # ---- the labels ---------------------------------------------------------------------
    canonical = check_labels()
    for code in ITEMS:
        assert short[code] == canonical[code], (
            f"{code} is drawn as {short[code]!r}, not the shared label {canonical[code]!r}")
    assert len({s.lower().replace(" ", "") for s in short.values()}) == 15, \
        "two rubric items now carry the same label"

    check_contrast()
    check_ink()
    check_no_hue()
    return below


def main():
    short = load_rubric_short()
    hum = human_items()
    stats = load_stats()
    ref = stats["performance"]["overall"]
    ref = dict(judged=float(ref["judged"]), ci=(float(ref["judged_ci"][0]),
                                                float(ref["judged_ci"][1])))

    # The stored overall rate and the one recomputed from the fifteen rows must agree, or
    # the band and the rows are two views of two different quantities.
    pooled = sum(hum[c]["yes"] for c in ITEMS) / sum(hum[c]["n"] for c in ITEMS)
    assert abs(pooled - ref["judged"]) < 1e-9, (
        f"the stored overall rate {ref['judged']:.6f} is not the rate the rows give "
        f"({pooled:.6f})")

    order = sorted(ITEMS, key=lambda c: -hum[c]["judged"])
    low = [c for c in order if hum[c]["ci"][1] < ref["ci"][0]]
    n_max = max(hum[c]["n"] for c in ITEMS)
    n_lo = min(hum[c]["n"] for c in ITEMS)
    assert (n_lo, n_max) == (64, 168), f"judged-n span is {n_lo}-{n_max}, not 64-168"
    d_lo, d_hi = dot_diam(n_lo, n_max), dot_diam(n_max, n_max)

    check(hum, ref, order, low, short)

    # ---- widths, measured from the strings they must hold ------------------------------
    w_code = text_w(ITEMS, SMALL)
    w_lab = text_w([short[c] for c in ITEMS], SMALL)
    # The column is as wide as its DIGITS, not as wide as its head. Round 9 sized it from
    # "marks of 170", 8.4 mm against 2.3 mm of digits, and spent the difference on the
    # gutter the eye had to cross. Both are right-aligned at x_n, so the head overhangs left
    # and nothing else moves.
    w_n = text_w([str(hum[c]["n"]) for c in ITEMS], SMALL)
    w_head_n = text_w([HEAD_N], SMALL)

    w_dag = text_w([DAGGER], GATE_PT)

    # The table runs left to right from one edge; the plot is anchored to the right margin
    # at a DECLARED width, and the junction between them is asserted. Round 8 gave the plot
    # whatever the columns did not use, which is how it came to spend 53 mm of void on an
    # axis range three rows need.
    x_code = X_LEFT
    # Each dagger sits GAP_DAG after ITS OWN code, so the six run ragged. The LABEL column
    # is still sized on the widest code, because a column cannot be ragged.
    dag_x = {c: x_code + text_w([c], SMALL) + GAP_DAG for c in ITEMS}
    x_lab = x_code + w_code + GAP_DAG + w_dag + GAP_CODE
    x_n = x_lab + w_lab + GAP_LAB + w_n          # right edge of the count column
    x_right = W - M_R
    w_plot = W_PLOT
    # The plot box stops TINT_OVERRUN short of the right margin while the row tint runs to
    # it, so the stripe brackets the scale at both ends and its right edge cannot be read as
    # a bar's terminus on 1.00. The width that buys is not lost: the dot-area key is set in
    # it, over the dots.
    x_plot = x_right - TINT_OVERRUN - w_plot
    gap_n = x_plot - x_n
    assert GAP_N_RANGE[0] < gap_n < GAP_N_RANGE[1], (
        f"the marks column and the plot box meet with {gap_n:.3f} in between them, outside "
        f"{GAP_N_RANGE}; re-balance GAP_LAB against W_PLOT")
    # 3.75 in is 154 mm per unit of pass rate. The tightest of the title's three clears the
    # band by 0.063 = 9.6 mm there, and VER-1's cap stops 3.1 mm inside it.
    assert 3.4 < w_plot < 4.3, f"the dot plot is {w_plot:.2f} in"
    # The head is registered to its column by its RIGHT edge, so everything left of that
    # edge reaches back over whatever is there. Only "marks" is set on the edge now, and
    # round 11's 7 mm of allowed reach-back is gone: the head must START clear of the
    # longest item label. `check_heads_over_own_column` measures the same thing on the
    # rendered ink.
    over = (x_n - w_head_n) - (x_lab + w_lab)
    assert over > 0.02, (
        f"the marks head opens {-over * 25.4:.1f} mm left of where the longest item label "
        f"ends; shorten HEAD_N, which is {w_head_n * 25.4:.1f} mm")
    # The longest label must not touch the count column.
    clear = (x_n - w_n) - (x_lab + w_lab)
    assert clear > 0.07, f"the longest label comes within {clear:.3f} in of the numbers"
    # Every dagger is the same distance from its own code, and none reaches the labels.
    assert all(x + w_dag < x_lab - 0.02 for x in dag_x.values()), (
        "a dagger reaches the label column; widen GAP_CODE")

    top, H = geometry()
    fig = plt.figure(figsize=(W, H))
    canvas = ax_at(fig, 0, 0, W, H)
    canvas.set_xlim(0, W)
    canvas.set_ylim(H, 0)
    canvas.set_facecolor("none")

    # One left edge for the title, the fifteen codes and the first bottom key.
    panel_letter(fig, "c", x=0.004, y=0.994)
    y_title = top["title"] + 0.100
    title, end = draw_title(canvas, x_code, y_title)
    assert end < W - M_R, f"the title runs {end - (W - M_R):.2f} in past the right margin"
    # The dot-area key shares the title's BASELINE and nothing else: 6 pt against 8 pt, the
    # chrome grey against the near-black, right-aligned at the margin while the title is
    # left-aligned at the code column, and GAP_SIZE_TITLE of white between them. This line
    # is where the denial fits; see SIZE_KEY.
    w_size = text_w([SIZE_KEY], SMALL)
    assert (x_right - w_size) - end > GAP_SIZE_TITLE, (
        f"the title ends at {end * 25.4:.1f} mm and a {w_size * 25.4:.1f} mm key "
        f"right-aligned at {x_right * 25.4:.1f} mm starts at {(x_right - w_size) * 25.4:.1f}"
        f" mm; they read as one line under {GAP_SIZE_TITLE * 25.4:.1f} mm")
    size_key = draw_size_key(canvas, x_right, y_title)

    cols = dict(code=x_code, label=x_lab, n=x_n)
    x_ref = x_of(ref["judged"], x_plot, w_plot)
    band = tuple(x_of(v, x_plot, w_plot) for v in ref["ci"])
    y_head = top["head"] + HEAD_LO
    heads = draw_heads(canvas, y_head, x_n, band, ref)

    # The head line is POSITIONED, not sequenced: the marks head on its column's right edge,
    # the reference's sentence right-aligned GAP_HEAD before the band's lower bound, and the
    # two bounds on the band's own edges, which is where the line ends. Round 12 ran the
    # first three left to right on one gap, which is what left a 12.02 mm space as the only
    # cue that the bounds had left the sentence series.
    w_head_full = text_w([HEAD_N + HEAD_N_TAIL], SMALL)
    w_lo = text_w([REF_BOUND.format(v=ref["ci"][0])], SMALL)
    x_ref_sent = band[0] - w_lo / 2 - GAP_HEAD - text_w([ref_text(ref)], SMALL)
    assert x_ref_sent - ((x_n - w_head_n) + w_head_full) > MIN_HEAD_OFF_COLUMN, (
        f"the marks head ends at {((x_n - w_head_n) + w_head_full) * 25.4:.1f} mm and the "
        f"reference's sentence starts at {x_ref_sent * 25.4:.1f} mm; they read as one run")

    tints = draw_row_tints(canvas, top["rows"], len(order), x_code - TINT_LEAD, x_right)
    draw_band(canvas, x_plot, top["rows"], w_plot, 15 * PITCH, ref, x_plot, w_plot)
    labels, counts, daggers, codes = draw_rows(canvas, cols, top["rows"], order, short,
                                               hum, dag_x)
    # Which rows land on the dashed reference. NOTHING IS DRAWN FROM THIS: round 13's white
    # underlay rendered as two 0.085 mm slivers that separated nothing and thinned the
    # reference to a dropped dash. The legend's sentence is generated from it.
    coincide_rows = coincident_rows(order, hum, ref, w_plot)
    plot, ref_line = draw_plot(fig, x_plot, top["rows"], w_plot, order, hum, n_max, low,
                               ref)

    # TWO FEET. The tick labels' own baseline carries the dagger's key at the left, under
    # the column of daggers, where a reader of a footnote call looks. The baseline below it
    # carries the interval specimen at the left margin and the axis name centred on its own
    # plot box. Round 11 put four 6 pt blocks of one grey on one line, two of them under the
    # plot box; round 12 dropped the dagger's key to get to two and lost the blocker's mark.
    gate_key, gate_right = draw_gate_key(canvas, min(dag_x.values()), top["axis"] + 0.105)
    # Snap the key onto the tick labels' OWN baseline. Matplotlib places a tick label from
    # the axes' pad and the font's metrics, so the baseline is not a number this script
    # owns; setting the key from a band constant leaves the two a fraction of a point apart
    # and the foot of the panel reads as two lines that nearly line up. The shift is
    # measured BOX TO BOX rather than box to baseline: a rendered text box hangs below the
    # baseline by the FONT's descent, not the string's, so "0.4" carries a descent it has
    # no descender for, and both strings are set at SMALL and carry the same one.
    fig.canvas.draw()
    tick_boxes = [t.get_window_extent() for t in plot.get_xticklabels()
                  if t.get_text().strip()]
    drop_in = ((gate_key[1].get_window_extent().y0 - min(b.y0 for b in tick_boxes))
               / fig.dpi)
    for t in gate_key:
        x, y = t.get_position()
        t.set_position((x, y + drop_in))
    y_key = top["keys"] + 0.094
    ci_right, ci_marks = draw_ci_key(canvas, x_code, y_key)
    name = draw_axis_name(canvas, x_plot + w_plot / 2, y_key)
    key_texts = [t for t in canvas.texts
                 if abs(t.get_position()[1] - y_key) < 1e-9 and t.get_text().strip()
                 and t is not name]

    # ---- what the drawing can and cannot resolve, printed into the build log -----------
    per_unit = w_plot / (X_HI - X_LO)
    tight = min(ref["ci"][0] - hum[c]["ci"][1] for c in low)
    ver = hum["VER-1"]
    narrow = min(hum[c]["ci"][1] - hum[c]["ci"][0] for c in ITEMS)
    assert narrow * per_unit * 72 > D_MAX + 4, "the narrowest interval is swallowed by its dot"
    assert d_lo >= 2.8, "the smallest dot falls under 2.8 pt"
    assert (d_hi - d_lo) / 72 * 25.4 > 0.65, \
        f"the dot sizes differ by only {(d_hi - d_lo) / 72 * 25.4:.2f} mm across a 2.6x span"
    assert text_w([X_NAME], SMALL) < w_plot - 0.10, \
        f"the axis name is {text_w([X_NAME], SMALL):.2f} in against a {w_plot:.2f} in box"
    # Two dots in adjacent rows can share an x (DEC-3 0.917 against DEC-2 0.916), so the
    # row pitch has to clear both dots with white left over.
    gaps = [PITCH * 72 - (dot_diam(hum[a]["n"], n_max) + dot_diam(hum[b]["n"], n_max)) / 2
            for a, b in zip(order, order[1:])]
    assert min(gaps) > 1.5, f"adjacent dots leave only {min(gaps):.2f} pt of white"

    clearance = check_keys_clear_plot(fig, [("interval specimen", ci_marks[0])],
                                      key_texts, x_plot, x_right)
    gap_name = check_axis_name_clearance(fig, plot, name)
    gap_before_name = check_key_line_blocks(fig, key_texts, name)
    gap_rows = check_row_spacing(fig, labels, order)
    gap_head = check_head_separation(y_head, top["rows"] + 0.5 * PITCH)
    check_type_floor(fig)
    check_drawn_axis_name(fig)
    check_counts_drawn(counts, hum, order, x_n)
    head_over = check_heads_over_own_column(fig, heads, cols, labels, order)
    head_clear = check_head_lines_clear(fig, heads, title)
    ref_box = check_ref_heads(fig, heads, band, x_ref)
    upper = [c for c in order if c not in low]
    upper_dots = [x_of(hum[c]["judged"], x_plot, w_plot) for c in upper]
    head_gaps, off_n, off_ref = check_head_anchors(fig, heads, x_n, band)
    size_box, size_after, size_drop = check_size_key(fig, size_key, title, heads, cols,
                                                     x_right, upper_dots)
    rule_clear, rule_cap = check_rule(plot, hum, w_plot)
    check_ceiling_once(fig, x_n)
    n_dag, dag_lo, dag_hi = check_daggers(fig, daggers, x_code, x_lab, gate_key[0])
    key_right, key_off, key_drop = check_gate_key(fig, gate_key, daggers, x_plot,
                                                  tick_boxes)
    gate_ink = check_gate_ink(fig, daggers, codes)
    ink_num, ink_chrome = check_text_ink(
        fig,
        list(labels.values()) + list(counts.values()) + list(codes.values())
        + [name, gate_key[0]] + [t for t in plot.get_xticklabels() if t.get_text().strip()],
        list(heads.values()) + key_texts + [gate_key[1], size_key])
    bare, bare_open = check_bare_runs(fig, tints, labels, counts, order, hum,
                                      x_plot, w_plot)
    n_tint, n_bare = check_row_tracking(tints, len(order), x_code, x_right)
    over_lo, over_hi = check_tint_overrun(fig, plot, tints, x_right)
    dash_on, dash_period, dash_step = check_dash_render()
    h_floor, placed_pt = check_placed_height(fig, gap_rows, H)
    # Rendered boxes, captured BEFORE `save_all`. savefig draws the figure at savefig.dpi
    # and leaves the renderer there, so a `get_window_extent` taken afterwards is measured
    # in 300 dpi pixels and divided by the figure's 150, and every length printed from it
    # comes out at half its size.
    head_box = {k: (t.get_window_extent().x0 / fig.dpi, t.get_window_extent().x1 / fig.dpi)
                for k, t in heads.items()}
    # The cap prints OVER the dashed reference, which is what lets round 11's break go: at
    # BIO-2 the two marks are 0.18 mm apart and the line used to break around the cap.
    assert ref_line.get_zorder() < 2, (
        "the dashed reference now draws over the intervals; a cap that lands on it would "
        "disappear into it, and the break that used to cover that case is gone")

    # ---- the empty region, measured, and what now crosses it ---------------------------
    # Twelve of the fifteen rows live above 0.75 while the axis starts at 0.38 to hold the
    # three that do not, so a region of paper runs from the marks column to the leftmost cap
    # of those twelve. It is arithmetic at 170 mm: see "Why the void survives". What changed
    # this round is that the row tint runs under the whole of it, so the region is empty of
    # marks but not of ink; the figure below is reported so the author can see the size.
    void_lo, void_hi = x_n, x_of(min(hum[c]["ci"][0] for c in upper), x_plot, w_plot)
    void_w = void_hi - void_lo
    void_frac = void_w * (len(upper) * PITCH) / (W * H)

    crossed_hi = ver["judged"] + CROSSED_FACTOR * (ver["ci"][1] - ver["ci"][0]) / 2
    half = {c: (hum[c]["ci"][1] - hum[c]["ci"][0]) / 2 for c in ITEMS}
    sep = {c: (ref["ci"][0] - hum[c]["ci"][1]) / half[c] for c in low}
    near_sep = (ref["judged"] - ver["ci"][1]) / half["VER-1"]
    # Marks the drawing cannot separate, stated as numbers rather than left for a reader to
    # measure off the page (round-10 review 7).
    #
    # THIS BELONGS IN AN SI TABLE, NOT IN THE FIGURE CAPTION. A caption that spends a
    # paragraph on which dots overlap describes the rendering, not the result, and the
    # standing complaint about these figures is that they carry too much text.
    #
    # The count is computed from the list so the sentence cannot contradict its own
    # enumeration. It did: the text read "Three marks" while naming four codes, because
    # "three" counted coincidences and a reader counts codes.
    coincidences = [
        f"BIO-2's lower bound is {hum['BIO-2']['ci'][0]:.3f} against the overall rate "
        f"{ref['judged']:.3f}, so its interval excludes the rate by "
        f"{hum['BIO-2']['ci'][0] - ref['judged']:.4f}, which the drawing cannot show at "
        f"{(hum['BIO-2']['ci'][0] - ref['judged']) * (w_plot / (X_HI - X_LO)) * 25.4:.2f} mm",
        f"BIO-4's estimate is {hum['BIO-4']['judged']:.3f} against the band's upper bound "
        f"{ref['ci'][1]:.3f}, so its dot prints on that edge",
        f"BIO-7's and DEC-3's lower bounds are both {hum['BIO-7']['ci'][0]:.3f}, inside the "
        f"same edge by {ref['ci'][1] - hum['BIO-7']['ci'][0]:.4f}",
    ]
    coincide = "; ".join(coincidences)
    legend_extra = LEGEND_EXTRA.format(
        ov=ref["judged"], ov_lo=ref["ci"][0], ov_hi=ref["ci"][1], near="VER-1",
        near_hi=ver["ci"][1], near_crossed=crossed_hi, n_lo=n_lo, n_max=n_max,
        sep_lo=min(sep.values()), sep_hi=max(sep.values()))
    si_coincidences = SI_COINCIDENCES.format(coincide=coincide)

    paths = save_all(fig, OUT)
    print(f"  panel fig2c   {W:.3f} x {H:.3f} in, plot {w_plot:.2f} in "
          f"({per_unit:.2f} in per unit), pitch {PITCH * 72:.2f} pt")
    print(f"  low rows      {' '.join(low)}  (95% interval wholly below the reference "
          f"band's lower bound {ref['ci'][0]:.3f}); all three conditional; "
          f"tightest clears by {tight:.4f} = {tight * per_unit * 25.4:.1f} mm")
    print(f"  near miss     VER-1 {ver['judged']:.3f} ({ver['ci'][0]:.3f}, "
          f"{ver['ci'][1]:.3f}) ends {ref['judged'] - ver['ci'][1]:.4f} under the point "
          f"estimate and INSIDE the band; at {CROSSED_FACTOR}x it would reach "
          f"{crossed_hi:.3f} and cross. Printed on its row, not argued from 1.2 mm")
    print(f"  reference     {ref['judged']:.4f} = sum(yes)/sum(n) over the 15 rows, so the "
          f"band is a mark-weighted mean of the plotted rows; band "
          f"{(ref['ci'][1] - ref['ci'][0]) * per_unit * 25.4:.1f} mm wide, "
          f"{band[0] * 25.4:.1f}-{band[1] * 25.4:.1f} mm; ONE head line: {ref_text(ref)!r} "
          f"ends at {ref_box['ref'][1] * 25.4:.1f} mm, then {ref['ci'][0]:.3f} centred on "
          f"the left edge at {sum(ref_box['lo']) / 2 * 25.4:.1f} mm and {ref['ci'][1]:.3f} "
          f"centred on the right edge at {sum(ref_box['hi']) / 2 * 25.4:.1f} mm; the "
          f"sentence runs under the title and clears its ink by "
          f"{head_clear['ref'][0] * 25.4:.2f} mm. ONE unbroken dashed line: the "
          f"break is gone and the intervals draw over it, so the "
          f"{len(coincide_rows)} coincident row(s) "
          f"{[c for _, c, _ in coincide_rows] or 'none'} are stated in the legend as "
          f"numbers instead")
    print(f"  conditional   {' '.join(c for c in order if c in GATED)}; {DAGGER} at "
          f"{GATE_PT} pt, {dag_lo * 25.4:.1f} mm after EACH code (ragged, not a column). "
          f"KEYED at the foot: {GATE_KEY!r} on the tick labels' baseline, its specimen "
          f"{key_off * 25.4:.1f} mm off the column the six sit in, {key_drop * 25.4:.1f} mm "
          f"= {key_drop / PITCH:.2f} x pitch below the last of them, ending "
          f"{(x_plot - key_right) * 25.4:.1f} mm clear of the plot box. Round 12 drew six "
          f"marks and keyed them nowhere against a title that names three. Ink at "
          f"{fig.dpi:.0f} dpi, darkest tenth out of 255, dagger vs its own code: "
          f"{'; '.join(f'{c} {v[2]:.0f}/{v[4]:.0f}' for c, v in sorted(gate_ink.items()))}; "
          f"medians {'; '.join(f'{c} {v[1]:.0f}/{v[3]:.0f}' for c, v in sorted(gate_ink.items()))}"
          f". Round 12 at {SMALL} pt measured a median of 188 against 107 on the 300 dpi "
          f"PNG. {GATE_DEPENDENCY[1]} "
          f"n={hum['BIO-6']['n']} tracks yes({GATE_DEPENDENCY[0]})={hum['BIO-5']['yes']} "
          f"(said in the legend, drawn in panel b)")
    low_ac1 = " ".join("{} {:.3f}".format(c, hum[c]["ac1"]) for c in low)
    worst_always = min(hum[c]["ac1"] for c in ITEMS if c not in GATED)
    print(f"  agreement     low AC1 {low_ac1}; worst unconditional {worst_always:.3f}  "
          f"(drawn in panel b, not here)")
    print(f"  coverage      printed per row AND in dot area; every row could carry "
          f"{CEILING} marks; judged {n_lo}-{n_max}; the 9 unconditional items lose "
          f"{sum(CEILING - hum[c]['n'] for c in ITEMS if c not in GATED)} of "
          f"{9 * CEILING}, and DEC-4 loses {hum['DEC-4']['abstain']} to abstentions")
    ung = sorted((hum[c]["n"] for c in ITEMS if c not in GATED), reverse=True)
    ung_d = [dot_diam(n, n_max) / 72 * 25.4 for n in ung]
    step = max(a - b for a, b in zip(ung_d, ung_d[1:]))
    print(f"  dot diameter  {d_lo:.2f}-{d_hi:.2f} pt for n {n_lo}-{n_max}, i.e. "
          f"{d_lo / 72 * 25.4:.2f}-{d_hi / 72 * 25.4:.2f} mm, a {(d_hi - d_lo) / 72 * 25.4:.2f}"
          f" mm range. WHAT IT RESOLVES: the {len(GATED)} gated items "
          f"({min(dot_diam(hum[c]['n'], n_max) for c in GATED) / 72 * 25.4:.2f}-"
          f"{max(dot_diam(hum[c]['n'], n_max) for c in GATED) / 72 * 25.4:.2f} mm) from the "
          f"{len(ung)} ungated ones ({min(ung_d):.2f}-{max(ung_d):.2f} mm). WHAT IT DOES "
          f"NOT: inside the ungated nine, n {min(ung)}-{max(ung)} spans "
          f"{max(ung_d) - min(ung_d):.2f} mm of diameter and the largest step between "
          f"adjacent ranks is {step:.3f} mm, which no reader resolves on paper. Three "
          f"reviews have asked for ONE diameter; the author's brief keeps the encoding and "
          f"the spec calls it mandatory, so the cost is reported rather than taken out. The "
          f"count is printed on every row and calibrates what the channel cannot")
    print(f"  empty region  {void_w * 25.4:.1f} mm from the marks column "
          f"({void_lo * 25.4:.1f} mm) to the leftmost cap of the top {len(upper)} rows "
          f"({void_hi * 25.4:.1f} mm) = {void_frac * 100:.1f}% of the panel, and NOT "
          f"closed; {(void_hi - x_plot) * 25.4:.1f} mm of it is INSIDE the plot box, where "
          f"a reader reads the scale. At 170 mm it is "
          f"{x_right * 25.4:.1f} - {TINT_OVERRUN * 25.4:.1f} - x_n - 0.403 w, so it shrinks "
          f"only by pushing x_n right or widening w past what the page has. It is no longer "
          f"BARE: {n_tint} of {len(order)} rows "
          f"carry the tint across the whole of it and the other {n_bare} are stripes of "
          f"paper between two that do. The longest run from a label to the row's OWN lower "
          f"cap is {bare[0]} at {bare[1] * 25.4:.1f} mm (round 11 measured to the plot box "
          f"and reported 3.1 mm); the longest run OUTSIDE the ink that holds the row is "
          f"{bare_open[0] or 'none'} at {bare_open[1] * 25.4:.1f} mm against the "
          f"{MAX_BARE_RUN * 25.4:.1f} mm limit. The axis cannot be broken: DEC-1's upper cap "
          f"{hum['DEC-1']['ci'][1]:.3f} sits above VER-1's lower cap "
          f"{hum['VER-1']['ci'][0]:.3f}. A stub box at its own 0.38-0.80 scale would not "
          f"reach the band at {ref['ci'][0]:.3f}, so the panel's own claim would stop being "
          f"visible. The structural answer is about 60 mm of plot box beside panel b. THAT "
          f"IS A FIGURE-LEVEL DECISION AND IT STANDS AS STACKED: round 6 need not re-derive "
          f"it, the measurement is here")
    print(f"  axis          scale {X_LO:.2f}-{X_HI:.2f}, RULE drawn the whole of it, first "
          f"label at {XTICKS[0]:.2f}, ticks every {XSTEP:.2f}, tick marks in {SPINE_INK} "
          f"with the rule and only the digits in {NUM_INK}. Round 13 drew the rule from "
          f"{XTICKS[0]:.2f} and left the lowest cap {rule_cap:.4f} only "
          f"{(rule_cap - XTICKS[0]) * per_unit * 25.4:.2f} mm from the terminus, so the "
          f"bottom interval read as CLIPPED; it now has {rule_clear * 25.4:.2f} mm of "
          f"visible rule to its left. Round 13 also coloured the four tick MARKS with the "
          f"labels, at 72% ink hanging off a 25% rule. Name-to-ticks "
          f"{gap_name * 25.4:.2f} mm")
    print(f"  keys          THE FOOT CARRIES TWO BASELINES. Ticks' baseline: {GATE_KEY!r} "
          f"at {min(dag_x.values()) * 25.4:.1f}-{key_right * 25.4:.1f} mm, then the four "
          f"tick labels. Below it: the interval specimen "
          f"{x_code * 25.4:.1f}-{ci_right * 25.4:.1f} mm, then {X_NAME!r} centred on its own "
          f"box {gap_before_name * 25.4:.1f} mm later and set in {NUM_INK} against the "
          f"key's {CHROME_INK}, so the quantity's name outranks the key beside it. Nothing "
          f"on either line enters the plot's span: the furthest mark or word stops "
          f"{clearance * 25.4:.1f} mm clear of the box at {x_plot * 25.4:.1f} mm")
    pair_lo = min(ref_box["lo"][0], ref_box["hi"][0])
    print(f"  head line     EVERY BLOCK ANCHORED, none sequenced, and the line ENDS ON THE "
          f"PAIR. {(HEAD_N + HEAD_N_TAIL)!r} with {HEAD_N!r} on the marks column's right "
          f"edge ({off_n * 25.4:.2f} mm off) | the reference's sentence right-aligned "
          f"{GAP_HEAD * 25.4:.1f} mm before the lower bound ({off_ref * 25.4:.2f} mm off), "
          f"ending at {ref_box['ref'][1] * 25.4:.1f} mm | the two bounds on the band's own "
          f"edges. Gaps MEASURE {' '.join(f'{g * 25.4:.1f}' for g in head_gaps)} mm against "
          f"{(ref_box['hi'][0] - ref_box['lo'][1]) * 25.4:.1f} mm INSIDE the pair, a ratio "
          f"of {(pair_lo - ref_box['ref'][1]) / (ref_box['hi'][0] - ref_box['lo'][1]):.1f}; "
          f"round 13 ran 5.6 before the pair against 3.3 inside it, a ratio of 1.7, and a "
          f"reader who took the positional rule from the pair misread 0.854. The marks head "
          f"starts {head_over * 25.4:.1f} mm right of the longest item label")
    print(f"  dot-area key  {SIZE_KEY!r} at "
          f"{size_box[0] * 25.4:.1f}-{size_box[1] * 25.4:.1f} mm ON THE TITLE'S BASELINE, "
          f"right-aligned at the margin, OVER the {len(upper)} upper dots, which span "
          f"{min(upper_dots) * 25.4:.1f}-{max(upper_dots) * 25.4:.1f} mm; "
          f"{size_after * 25.4:.1f} mm after the title's last glyph and "
          f"{size_drop * 25.4:.1f} mm above the head line. IT CARRIES THE DENIAL: round 13 "
          f"drew 'dot area = marks' on the head line, which states the mapping and leaves "
          f"the forest plot's rule standing, and these data invert that rule -- BIO-5 draws "
          f"{dot_diam(hum['BIO-5']['n'], n_max) ** 2 / dot_diam(hum['BIO-6']['n'], n_max) ** 2:.2f}"
          f"x the area of BIO-6 on an interval "
          f"{(hum['BIO-5']['ci'][1] - hum['BIO-5']['ci'][0]) / (hum['BIO-6']['ci'][1] - hum['BIO-6']['ci'][0]):.1f}"
          f"x wider. The denial is {text_w([SIZE_KEY], SMALL) * 25.4:.1f} mm against "
          f"{(x_right - band[1] - w_lo / 2 - GAP_HEAD) * 25.4:.1f} mm of head line free "
          f"right of the upper bound, so the head line could not hold it; the title's "
          f"baseline has {(x_right - end) * 25.4:.1f} mm free after the title")
    print(f"  type ink      TWO LEVELS, measured at {fig.dpi:.0f} dpi on the darkest tenth "
          f"of each glyph. Data weight {NUM_INK}: 15 codes, 15 labels, 15 counts, 4 tick "
          f"labels, 6 daggers, the axis name; the LIGHTEST of them reaches "
          f"{ink_num:.0f}/255. Apparatus {CHROME_INK}: the head line, the dot-area key, the "
          f"interval key, the dagger key's words; the DARKEST of them reaches "
          f"{ink_chrome:.0f}/255, "
          f"{ink_chrome - ink_num:.0f} levels apart. Round 12 set the counts and the four "
          f"tick labels in the apparatus ink, 32 levels lighter than the words on their "
          f"own baselines")
    sep_ink, band_step, dash_step, tint_step = check_ink()
    print(f"  ink           spine {SPINE_INK} at luma {luma(SPINE_INK):.2f}; row tint at "
          f"{luma(ROW_TINT):.3f} = {tint_step:.3f} below paper; band {BAND} at "
          f"{luma(BAND):.2f} = {band_step:.3f} below paper and "
          f"{luma(ROW_TINT) - luma(BAND):.3f} below the tint it is drawn over; dashed "
          f"reference {REF_INK} at {luma(REF_INK):.2f} = {dash_step:.3f} below the band, "
          f"{REF_LW} pt; faintest data {PLAIN_CI} at {luma(PLAIN_CI):.2f}, "
          f"{sep_ink:.2f} clear of the chrome; LOW_CI = LOW, "
          f"{luma(PLAIN_CI) - luma(LOW_CI):.2f} below PLAIN_CI")
    print(f"  dashes        declared {REF_DASH_PT} pt, PASSED as "
          f"{tuple(round(d, 2) for d in REF_DASH)} because matplotlib multiplies a dash "
          f"tuple by the {REF_LW} pt width; MEASURED on the raster at {dash_on:.2f} pt on a "
          f"{dash_period:.2f} pt period, reaching a {dash_step:.2f} step from paper. Round "
          f"11 passed {REF_DASH_PT} and printed 2.88 on a 3.84 period")
    print(f"  columns       code+title {x_code:.2f} | {DAGGER} {dag_lo * 25.4:.1f} mm after "
          f"each code ({min(dag_x.values()) * 25.4:.1f}-{max(dag_x.values()) * 25.4:.1f} mm "
          f"ragged) | label {x_lab:.2f} | marks {x_n:.2f} (right, digits "
          f"{w_n * 25.4:.1f} mm, head {w_head_n * 25.4:.1f} mm) | plot {x_plot:.2f} "
          f"(junction {gap_n * 25.4:.1f} mm); label-to-count gutter "
          f"{((x_n - w_n) - (x_lab + w_lab)) * 25.4:.1f} mm; rows clear by "
          f"{gap_rows:.2f} pt; head clears row 1 by {gap_head * 25.4:.2f} mm = "
          f"{gap_head / PITCH:.2f} x pitch")
    print(f"  row tint      {n_tint} tinted, {n_bare} bare, alternating from row "
          f"{TINT_FIRST}; each stripe {PITCH * 25.4:.2f} mm tall and "
          f"{(x_right - x_code + TINT_LEAD) * 25.4:.1f} mm wide, from "
          f"{(x_code - TINT_LEAD) * 25.4:.1f} to {x_right * 25.4:.1f} mm, UNDER the "
          f"reference band. It OVERRUNS the drawn rule at both ends: "
          f"{over_lo * 25.4:.1f} mm left of {X_LO:.2f} and {over_hi * 25.4:.1f} mm "
          f"right of {X_HI:.2f}, so the stripe brackets the scale and its right edge "
          f"is not a terminus on the axis maximum. Round 12 ended it at 165.61 mm against a "
          f"rule ending at 165.69, and on BIO-5 a 2.96 mm grey rectangle ran 44.8 mm past "
          f"that row's own cap and stopped on 1.00")
    print(f"  height        DECISION CLOSED at {PLACED_H_MM:.1f} mm, the panel's own built "
          f"height ({H * 25.4:.1f} mm); every {SMALL} pt string prints at "
          f"{placed_pt:.2f} pt. The brief asks 53 mm and the FLOOR is {h_floor:.1f} mm: "
          f"fifteen rows are {15 * PITCH * 25.4:.1f} mm at a pitch leaving {gap_rows:.2f} pt "
          f"of white between labels, squeezing that to the {MIN_ROW_WHITE_PT} pt floor "
          f"saves {H * 25.4 - h_floor:.1f} mm and no more, and title, head, ticks and keys "
          f"add {(H - 15 * PITCH) * 25.4:.1f} mm. At 53 mm every {SMALL} pt string falls to "
          f"{SMALL * 53 / (H * 25.4):.1f} pt. FIGURE 2's PAGE BUDGET MUST CARRY "
          f"{H * 25.4:.1f} mm FOR PANEL c; the only route to 53 mm deletes the six "
          f"conditional rows the title's claim is about, and that is not this script's to "
          f"take. PLACED_H_MM fails the build below the floor")
    print(f"  labels        shared from fig2data; BIO-7 "
          f"{load_rubric_short(raw=True)['BIO-7']!r} -> {short['BIO-7']!r}")
    print("  FOR THE LEGEND")
    print(f"    {LEGEND}")
    print(f"    {legend_extra}")
    print("  FOR THE SI TABLE, not the legend")
    print(f"    {si_coincidences}")
    print(f"  wrote {paths['png']}")


if __name__ == "__main__":
    main()
