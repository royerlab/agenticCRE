# c03 / noto16c03foxa2: highest by-eye score, no axial fluorescence in the images

Recorded 2026-08-19. This result was produced during the 2026-08-17 processing run and
existed only in agent output and conversation until now. Writing it down because it is a
negative result on the construct the wet lab scored highest, and an unrecorded negative
result on the best performer is the most expensive kind to lose.

> **Retracted 2026-08-19 (second correction, at the end of this file).** The
> predicted-versus-observed join below reads predicted **T**. Under Tol2 random
> integration T has no counterpart in an image, so that join tests nothing. The table is
> kept as the record of what this file first claimed. Read "Second correction" before you
> quote any row of it.

## The two facts, and they pull against each other

**By the wet lab's count, c03 is the best construct in the batch.** From
`curation.csv` on scratch, 2026-08-10. The bench count stands. The table below joined
that count to predicted **T**, and **that join is retracted**. `log_gap` is added
because `log_gap`, not T, is the quantity a Tol2 image can carry. Predictions read from
`analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta`:

| predicted rank by T | design | T (retracted as an observable) | log_gap | healthy | n GFP | GFP rate |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `ISM_random_seed_42` | ~~1.119~~ | 1.725 | 43 | 3 | 7.0% |
| 3 | `ISM_NOTO16_C02_noto_v2` | ~~1.058~~ | 1.716 | 25 | 0-1 | 0-4% |
| **4** | **`ISM_NOTO16_C03_foxa2`** | ~~**1.031**~~ | **1.559** | **35** | **12** | **34.3%** |
| — | `1_55_attB_1tbxta` (control) | — | — | 13 | 2 | 15.4% |
| — | `3_56_attB_Hs_T3_tbxta` (control) | — | — | 15 | 1 | 6.7% |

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
2. **Image c03 with a thinner optical section.** An earlier version of this item blamed
   lateral resolution and was wrong. c03's pixel size is 2.60 to 2.67 um, so a 40 to
   55 um notochord spans 15 to 21 px across and is sampled. The obstacle is axial. The
   computed optical section is 26.4 um on `c03-1` and `c03-2` and 43.0 um on `c03-3` and
   `c03-4`, comparable to the notochord diameter itself, so each frame integrates the
   notochord together with the tissue above and below it. Both figures come from
   `specificity.csv`. Raising magnification alone does not fix this; raising numerical
   aperture or taking a confocal section does.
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

## Second correction, 2026-08-19: predicted T is not an observable under Tol2

Yang-Joon overturned the join at the top of this file. He is right, and the reason comes
from the transgenesis method.

**These embryos are Tol2 F0 transgenics.** Tol2 integrates at a random site, so every
construct sits in a different chromatin context and carries a different position effect.
Copy number varies per embryo, and an F0 animal is mosaic, so copy number varies from
cell to cell inside one embryo. Absolute fluorescence therefore measures four things at
once: the construct, its integration site, its copy number and the cell it is read in.
The construct's contribution cannot be separated from the other three. Predicted **T** is
a target-activity number, so nothing in a Tol2 F0 image corresponds to it.

**A within-embryo ratio does correspond to a prediction.** Take the target tissue over an
off-target tissue in the same embryo. Integration site and copy number multiply numerator
and denominator by the same factor in the same cells and cancel. Exposure, camera gain and
illumination cancel for the same reason. The prediction that matches that observable is
**log_gap**, which is target against off-target, so log_gap replaces T as the quantity
this project compares images to.

**The retracted claim.** This file concluded that predicted T does not track observed
performance, and treated that as a negative result about the pipeline's ranking. Withdraw
it on two counts. T was never expected to translate, so its failure to track measures
nothing. And the observed side was an n-GFP-positive-embryo count, which measures
transgenesis efficiency and by-eye detectability, not specificity. The join had no
prediction on one side and no specificity measurement on the other.

### The corrected claim: specificity is the right observable, and this panel cannot test it

`scripts/wetlab_validation/08_specificity.py` implements the within-embryo log ratio

```
L = ln[ (target_mean - background) / (off_target_mean - background) ]
```

with sixteen validity gates in front of it. It ran on all 23 imaged series.
**It returned no value.** All 23 rows of
`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/specificity/specificity.csv`
carry `value_status=REFUSED` and an empty `L`. That refusal is the intended behaviour of
the gates.

Three of the reasons are structural. No acquisition and no analysis removes them.

1. **Two of the three imaged designs are predicted tied.** `ISM_random_seed_42` has
   log_gap 1.725 and `ISM_NOTO16_C02_noto_v2` has 1.716, a gap of 0.009 log units, a
   ratio difference of 0.9%. No imaging assay resolves that at any sample size.
2. **Three designs were imaged.** With three points the only testable proposition is
   that c03 ranks lowest. Under random ordering that proposition carries p = 1/3 even
   with a perfect instrument.
3. **This panel cannot separate the T hypothesis from the log_gap hypothesis.** Across the
   six notochord designs in the FASTA, Spearman rho between T and log_gap is **0.928**
   (p = 0.008, `scipy.stats.spearmanr`, ties averaged). Choosing log_gap over T is correct
   on the Tol2 argument above, and these six sequences cannot demonstrate it.

The remaining reasons are fixable, and each is measured in the CSV:

- **No hand-drawn target mask exists.** `mask_provenance` and `two_drawers` fail on 23 of
  23 series. The automatic geometric band is retired.
- **The region definition sets the answer.** `region_stability` exceeds its 0.166 log
  tolerance on 18 of 23 series. Five of those come from `downsample_step` settings that
  the module's own `specimen_mask` gate rejects; dropping that axis leaves **12 of 23**
  still over tolerance, and `tbxta/embryo3/Pos0` falls from a 1.250 swing to 0.167.
  Recomputed from `region_sensitivity.csv`.
- **The provisional values do not reproduce the qualitative impression.** Over the sweep
  rows, excluding `downsample_step`, provisional L spans [-0.376, +0.336] for
  `randomseed`, [-0.454, +0.046] for c02 and [-0.024, +0.453] for c03. Each design's own
  span, 0.48 to 0.71, is larger than the 0.166 that separates the best and worst predicted
  design on this panel. c03 is not the lowest of the three. Do not quote these numbers as
  a result; they exist to show that the region choice, not the enhancer, moves L.
- **A region mean carries far fewer independent samples than it has pixels.** Effective
  independent samples, the squared ratio of per-pixel noise to the spread over 400 sham
  placements of the same region shape, has median **13.0** over the 19 series where it
  computed, range 0.085 to 856. On the three Micro-Manager fields it is 0.085, 0.100 and
  0.151, all below one, because the background field varies more across the region than a
  single pixel varies. Shading correction was off on all 20 Leica series, so this assay
  requires flat-fielding first.
- **No design-versus-design comparison exists at matched optics.** The 23 series fall into
  17 optics classes. One class holds two constructs, and it pairs a design against the
  positive control. Zero classes hold two designs.

### One earlier refusal reason must not be quoted

The `hot_enrichment` gate reported that the automatic band was "DEPLETED of the signal it
claims to localise", at 0.827x on `randomseed/embryo1/Pos0` and 0.027x on
`tbxta/embryo3/Pos1`. Those two figures are an artifact of the denominator. The gate drew
its bright-pixel pool from the whole specimen including the yolk, while the tissue it
partitions into target and off-target is the axial trunk only. The yolk holds most of the
bright pixels, 89.4% on `tbxta/embryo3/Pos1`. Renormalised over the axial trunk the two
values become 1.275x and 1.590x, both enriched, and 11 of 23 series flip from fail to
pass. The gate over-refused, so it created no false positive, and the sentence that
justified retiring the band does not survive a change of denominator. Retire the band on
`region_stability` and `band_area_share` instead, which do not depend on that choice.

### What replaces the top of this file

The images contain no measurement of c03's specificity, and none of any other design's.
That was already the conclusion of the first correction, reached from the yolk argument.
The specificity measurement now reaches it independently and quantitatively. What changed is
the identity of the withheld quantity. It is a log_gap ranking, which is a real observable
that this panel cannot deliver. The T ranking withheld earlier was never an observable at
all.

Two constants of the earlier text still hold. No reporter-free specimen was imaged, so
there is no autofluorescence floor. Fluorescence in the yolk sits outside the oracle's
25-label vocabulary and tests nothing.
