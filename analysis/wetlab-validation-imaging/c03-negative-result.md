# c03 / noto16c03foxa2: highest by-eye score, no axial fluorescence in the images

Recorded 2026-08-19. This result was produced during the 2026-08-17 processing run and
existed only in agent output and conversation until now. Writing it down because it is a
negative result on the construct the wet lab scored highest, and an unrecorded negative
result on the best performer is the most expensive kind to lose.

## The two facts, and they pull against each other

**By the wet lab's count, c03 is the best construct in the batch.** From
`curation.csv`, 2026-08-10, joined to the predicted ranking in
`analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta`:

| predicted rank | design | T | healthy | n GFP | GFP rate |
|---:|---|---:|---:|---:|---:|
| 1 | `ISM_random_seed_42` | 1.119 | 43 | 3 | 7.0% |
| 3 | `ISM_NOTO16_C02_noto_v2` | 1.058 | 25 | 0-1 | 0-4% |
| **4** | **`ISM_NOTO16_C03_foxa2`** | **1.031** | **35** | **12** | **34.3%** |
| — | `1_55_attB_1tbxta` (control) | — | 13 | 2 | 15.4% |
| — | `3_56_attB_Hs_T3_tbxta` (control) | — | 15 | 1 | 6.7% |

**By the images, c03's fluorescence is yolk-coincident and not axial.** All four c03
series were rendered and inspected. Fluorescence follows the round yolk mass of every
embryo. Trunks are dim, including on larvae whose trunks are cleanly resolved in
brightfield, which is the case where an axial signal would be easiest to see. No bright
axial line appears at those positions in any of the four series. c03 has the best
normalised focus scores in the batch, so this is not a focus problem.

Supporting measurements:

- Signal is specimen-confined — 99.9% of the brightest 0.1% of pixels fall inside the
  brightfield tissue mask — but only weakly tied to tissue density (r = 0.12 to 0.31),
  so it is not simply tracking thickness.
- Per-specimen brightness above background is **graded and unimodal**, spread 1.30 to
  3.24x, with no fluorescence-negative specimen anywhere in c03. A mosaic F0 reporter
  should give a bimodal population: non-integrants dark, integrants bright. Every
  embryo glowing a little is what a shared autofluorescence baseline looks like.
- The two brightest objects in the `c03-1` / `c03-2` field are **debris**, not tissue: a
  69x70 px round particle, aspect ratio 0.99, at an identical centroid in both frames to
  within 1 px, reading 6.67x background in transmitted light where actual tissue averages
  2.83x. It was setting the display ceiling until a gate refused the class.
- `c03-1` and `c03-2` are the **same field**, correlation +0.775 with that debris
  particle at a matched centroid. Had they paired they would have presented a duplicate
  as a replicate.

## Why both facts cannot be taken at face value

If c03's fluorescence is yolk autofluorescence, then a by-eye clutch screen scoring
"GFP-positive" may be counting that autofluorescence. In that case the 12 and the 34.3%
are not measuring reporter expression, and the predicted-versus-observed join above is
not measuring what it appears to.

The join and this negative result therefore do not stand independently. Neither is safe
to quote alone:

- Quoting the join alone says the pipeline's 4th-ranked design outperformed its 1st and
  beat both literature controls.
- Quoting the images alone says the best-scoring construct shows no notochord expression.

**Nothing available settles which reading is right**, because there is no imaged
reporter-free control. `EKW WT` and `EKW #077` were injected and raised and scored
0 of 64 healthy embryos by eye, and were never imaged. Without a reporter-free specimen
at matched exposure the mNeonGreen autofluorescence floor is unmeasured, so "above
background" cannot be separated from "expressing".

## What would settle it

1. **Image wild-type siblings at matched exposure.** One session. This gives the
   autofluorescence floor and decides whether c03's signal is expression at all.
2. **Image c03 at higher magnification.** All four series sit at 2.411 to 2.473x, where
   an embryo is too small to resolve tissue-specific expression. The other constructs
   have 5x to 8.2x series; c03 has none. At 2.4x these are clutch-level screening
   frames, not localisation frames.
3. **Ask how "GFP-positive" was scored at the bench** — under what filter, at what
   magnification, and whether yolk glow counted.

## What can be said now

That c03 was scored highest by eye and shows no resolvable axial fluorescence in the
frames available, that the frames available cannot resolve axial fluorescence at their
magnification, and that no autofluorescence floor exists to anchor either observation.
Nothing stronger.

## Correction, 2026-08-19: yolk is outside the model, not a low-specificity result

This document filed c03's yolk-coincident fluorescence as a specificity failure. That
framing is wrong, and the reason is checkable.

**The oracle has no yolk head.** The audits score against a 25-label cell-type
vocabulary, verified by reading `analysis/notochord-16hpf/multisite/offtarget_profiles.csv`
on main: adaxial cell, brain, common myeloid progenitor, ectodermal cell, floor plate,
hatching gland cell, head mesenchyme, heart, hematopoietic system, lateral mesoderm,
lens placode, midbrain hindbrain boundary, myotome, neural crest, neural tube,
notochord, optic vesicle, otic placode, paraxial mesoderm, periderm, pronephros, somite,
spinal cord neural tube, telencephalon, trigeminal placode. **No label contains "yolk".**
The nearest is `periderm`, the enveloping layer, which is not yolk.

So the model issued no prediction for yolk. Fluorescence there can neither confirm nor
refute one, and **is not a specificity measurement at all.** Calling it low specificity
implies a prediction was tested and missed. None was.

Any observation from these images falls in one of three classes, and two classes is what
let this result be misfiled:

| class | for a notochord design | what an observation there means |
|---|---|---|
| target | notochord | tests predicted target activity |
| predicted off-target | floor plate at 0.368x; past ~60 hpf pigment lineage and RPE | tests predicted specificity |
| **outside the model** | **yolk**, and anything else absent from the 25 labels | **tests nothing; most likely autofluorescence** |

c03's signal sits in the third class. The correct statement is that **the images contain no
measurement of c03's specificity**, not that its specificity is poor. Whether the yolk
signal is autofluorescence or something else stays unresolved for the same reason as
before: no reporter-free specimen was imaged, so there is no floor.

The same three-class test applies to the MHB round now being injected. Telencephalon,
neural tube and optic vesicle are **predicted** off-targets there — telencephalon activity
exceeds target at 1.025 to 1.055x across three designs — so signal in them is the expected
pattern and must not be graded as failure. Yolk signal in an MHB arm would again be
outside the model.
