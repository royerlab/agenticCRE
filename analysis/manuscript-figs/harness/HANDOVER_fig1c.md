# panel_fig1c.py — handover from the stood-down round-6 agent

Two agents edited this file at once on 2026-10-23 (my dispatch error: I ran two workflows
over the same panel). One was converting the micrographs to as-acquired; the other was
fixing layout. Their edits are interleaved in the live file. This records what the layout
agent did, so its work can be kept or dropped deliberately rather than lost in the merge.

Its snapshot, before the last two writes of the other agent landed:
`<scratch>/panel_fig1c.mine.py`

---

## KEEP — independent of the image pipeline

`BASE_BOTTOM`, `GROUP_WHITE_MM`, `SPINE_CLEAR`, `PHASES`, `XLIM`, the `OPEN_KEY` wording,
the `dot_stack` phase search, the spine-bounds block moved below the rug, the one-line rug
name, the open key's new position, `value_art = []`, the row-label ladder, the group-white
assert, `solve_strip`, the tag-alignment block in `main`, the `dead_right` check,
`_assert_one_accent`'s heavy-cut check, `measure_weight` on `imaged`.

| Fix | Number | Verified? |
|---|---|---|
| open key out of the group gap | `BASE_BOTTOM` 0.55 -> 1.055 row units, opening a 4.00 mm band; 0.70 mm white above and below | ran |
| spine padding | `SPINE_CLEAR = 1.5` radii: 1.19 mm right, 0.70 mm left. `XLIM` 1.59 -> 1.48 | ran |
| strip pitch | `solve_strip` now maximises pitch subject to clearance >= 0.70 mm, instead of maximising clearance (whose ceiling is ~0.75 mm). Pitch binds at 9.49 mm | ran |
| dot-plot stack height | `dot_stack` searches 60 bin-grid phases, keeping the one that minimises (tallest column, worst displacement). Bins stay one width, so column separation is unaffected | ran |
| row-label ladder | imaged = accent + heavier cut; shipped-not-imaged = accent; not shipped = `GREY["mid"]` | ran |
| tag alignment | tags move to the measured left edge of the row-label column; assert within 0.6 mm of their block's first ink | ran |
| 500 um bar at 6 pt | `SCALEBAR_SPAN` 0.30 -> 0.32; label `TINY` -> `SMALL` | **NOT RUN** |

**The dot-stack fix was a latent bug, not a review finding.** Wilkinson bins were anchored on
the smallest value, so the tallest column was a property of where the edges fell. Changing
`XLIM` span from 1.49 to 1.38 — the same printed bin width of 1.262 mm — took the tallest
column from 3 rings to 5, and the rug climbed into the design row above. Anyone changing
`XLIM`, `AX_W` or the marker size will hit this again.

---

## DROP — the yolk markers, retired with the inverted tiles

`glyph_open_arrow`, `YOLK_RIM` and the four `YOLK_*` constants, `yolk_mark`, the `yolk` list
and its call in `draw_micro`'s signal branch, the second note line and `2 * NOTE_H` in
`GRID_H`, and the `yolk` entries in `draw_micro`'s return, `main`'s unpack and its print.

**Budget consequence.** If the yolk goes, `BASE_BOTTOM` loses the 1.24 mm the second note
line paid for. Either keep the note at two lines, reduce `BASE_BOTTOM` to about 0.80 and
accept a tighter band under the rug, or move the open key back beside the rug. The binding
constraints are `row_pitch_for`'s `KEY_HEAD_MM` assert and `solve_strip`'s 0.70 mm floor,
both of which bind at a row pitch near 3.71 mm.

---

## CHANGED SIGNATURES — all have callers in `main`

- `draw_plot` returns 15 items (adds `spine_pad_mm`; `value_gap` became `group_white`, a pair)
- `scalebar` returns 6 (adds the label width)
- `draw_micro` returns 13 with the yolk, 12 without

---

## THE PRINTED VALUES — the rule matters more than the digits

Two of five rows printed a value and three did not, with no rule a reader can see. Top to
bottom the discs sit at 1.385, 1.405, 1.274, 1.197, 1.115: four descend and **the top two
invert**, because rows are ordered by what the run did with each molecule, not by the axis.
Partial labelling put that inversion exactly where the eye lands first.

Printing all five in a shared column past the leading disc leaves the bottom row's number
11.4 mm from its own mark. Printing none costs two digits. The two leading discs stand
0.7 mm apart, 46% of a disc diameter, which is visible at 170 mm, and the caption carries
1.3841 and 1.4038 to four places.

**ALL FIVE OR NONE. Two of five is the defect, whichever way it is resolved.**

---

## MICROGRAPH GEOMETRY — properties of the plate, unaffected by as-acquired

- source frames 748 x 391 px, aspect 1.9130
- plate scale: the author's own 500 um bar spans 191 px of a 744 px tile at 300 dpi,
  so 0.3836 px/um in frame pixels
- **brightfield and fluorescence of one construct ARE registered to each other** — same
  frame, same field, one crop. A position measured on one row can be drawn on the other.
  This is the only registration the panel has.
- **the two embryos are NOT registered to each other and no common anatomical crop exists.**
  C02 is extended, random start 42 is curled. Both are right-registered and differ in empty
  field on the left, so any box tight enough to drop random 42's empty field cuts C02's tail,
  where C02 expresses out to column 0.967. Do not try to crop them to a common frame.
- the merge/signal pairing is recoverable from the pixels alone by green-excess correlation,
  and that check does not depend on the display mapping

---

## THE YOLK IS BIOLOGY, NOT DISPLAY — carry this into the caption

A 2 dpf yolk autofluoresces across the whole mNeonGreen band, and it is the largest object in
both frames. Under the old inverted mapping its rim was C02's largest connected dark object
(636 px) and held 225 of random 42's 598 dark pixels. **As-acquired it will be bright rather
than dark, and it will still be the largest thing in both frames.**

The arrowhead that marked it is retired with the inversion, but the misreading it was drawn
for is a property of the specimen, not of the processing. A reader will see a large bright
yolk and may take it for reporter signal. The caption must say so.

---

## WHAT DID NOT WORK — do not re-attempt

- **Both in-plot strings on one left edge.** "20 natural notochord windows, 15 genes" is
  38 mm of 6 pt type with only 34 mm free right of the last ring. It wrapped into the band
  the open key needs. Resolved by sending "15 genes" to the caption.
- **Buying that band from the axis furniture.** Dropping `labelpad` 5.0 -> 2.0 pt frees
  1.06 mm and leaves 0.7 mm between tick labels and axis label, on a page whose other gaps
  run 2.2 to 4.3 mm. Rejected.
- **Vetoing an arrowhead on a single dark pixel.** Every side of the random-42 ring failed,
  because a mosaic F0 tile carries scattered single pixels everywhere. A share-of-box test
  (0.4%) was the working form. **General lesson: on a mosaic F0 tile, "is this patch empty"
  must be a share, not a minimum.**
- **Pointing a mark at a rim 2.0 mm from its tile edge.** Pick the side from the pixels, not
  by eye.

---

## UNVERIFIED — must be checked before this ships

The 500 um scale bar at 6 pt **never rendered**. A 7.62 mm bar covers twice the field of the
3.81 mm one and may reach the embryo; `BAR_FIELD_FLOOR` (0.72) checks that patch on the drawn
pixels. Whoever lands it must see that assert pass.

250 um at 5 pt is **not** a fallback: its label measured 5.51 mm over a 3.81 mm bar, so the
number overhung the length it named on both sides.
