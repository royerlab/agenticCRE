# Wet-lab validation imaging — first batch, 2026-08-10

Vera Janssen and Gordon injected synthetic enhancers into zebrafish and imaged the
embryos in brightfield and GFP on a Micro-Manager rig. This theme holds the
processed images and the pipeline that made them.

| Arm | Role | Fields of view |
|---|---|---|
| `tbxta` | **positive control** — known notochord driver | `Pos0`, `Pos1` (11 z-planes each) |
| `randomseed` | **design under test** — optimised from a random seed | `Pos0` (16 z-planes) |

Both target **notochord**. `randomseed` is not a negative control; it is the
pipeline's design. There is **no negative control in this batch**.

## What Tol2 lets these images test

**Read this before quoting any brightness from this theme.** Every embryo here is a Tol2
F0 transgenic. Tol2 integrates at a random site, so each construct sits in a different
chromatin context. Copy number varies per embryo, and an F0 animal is mosaic, so copy
number also varies from cell to cell inside one embryo.

**Absolute fluorescence therefore measures four things at once**: the construct, its
integration site, its copy number and the cell it is read in. The construct's contribution
cannot be separated from the other three. No absolute brightness in this theme carries
construct-level meaning, within an arm or across arms.

**A within-embryo ratio of target tissue to off-target tissue does.** Integration site and
copy number multiply numerator and denominator by the same factor in the same cells, so
they cancel. Exposure, camera gain and illumination cancel for the same reason, which is
what makes the ratio the one quantity that could survive a cross-rig comparison.

The prediction that matches that observable is **log_gap**, target against off-target.
Predicted **T**, target activity alone, has no counterpart in a Tol2 F0 image. A join of
predicted T to observed brightness or to a GFP-positive-embryo count tests nothing. One
such join was published in `c03-negative-result.md` and is retracted there.

## Figures

| File | Contents |
|---|---|
| `figures/tbxta_stitched_brightfield.png` | Positive control, brightfield, two stage positions stitched |
| `figures/tbxta_stitched_gfp.png` | Same field, GFP, green lookup table |
| `figures/tbxta_stitched_overview.png` | Labelled nine-panel sheet: both channels across three projections and two contrast modes, with the acquisition settings printed |
| `figures/randomseed_brightfield.png` | Design under test, brightfield, its single field of view |
| `figures/randomseed_gfp.png` | Same field, GFP, green lookup table, on the `tbxta` display range |
| `figures/randomseed_overview.png` | The same nine-panel sheet for the design arm, with the plane selection printed in the header |
| `figures/v1_tbxta_stitched_bf.png` | V1 batch, tbxta, brightfield, two positions stitched, uniform crop |
| `figures/v1_tbxta_stitched_fp.png` | Same field, mNeonGreen, green LUT, background subtracted |
| `figures/v1_tbxta_stitched_composite.png` | Greyscale brightfield with green fluorescence added |
| `figures/v1_randomseed_bf.png` | V1 batch, random-seed design, brightfield, uniform crop |
| `figures/v1_randomseed_fp.png` | Same field, mNeonGreen, on the tbxta display range |
| `figures/v1_randomseed_composite.png` | Greyscale brightfield with green fluorescence added |

The ten panel figures are downsampled to 1600 px on the long edge and the two
overview sheets are capped at 1800 px. All twelve are then palette-quantised
for the repository. Full-resolution panels stay on scratch (see below).

**How the stitch was built.** `Pos0` and `Pos1` are two stage positions on **one
embryo**, at identical stage X and 561.4 um apart in Y. Normalized
cross-correlation over candidate row shifts peaks at 768 rows, -16 columns, so
the frames overlap by 1280 of 2048 rows — 62%. Each field clips the animal on its
own; the stitch does not. Assembled with a feathered linear blend across the
overlap.

**Projection.** Ten focus-selected planes per tile. Planes are chosen by focus and
off-embryo background rather than by position, because the leading planes of some
stacks are focused on the dish rather than the embryo. Depth is 180 um: N planes
at a 20 um step spans (N-1) x 20.

**Contrast.** One display range per channel across every field of view. Per-image
autoscaling would pull the design arm's apparent brightness toward the positive
control and manufacture an agreement that is not in the data. The `_auto` variants
on scratch exist for presentation and are badged "not for arm comparison"; they
must never be used to compare arms.

**Stitched images are display only.** The overlap would be double-counted and the
blended pixels are interpolated, so no measurement reads them.

**The design arm has one field of view.** `randomseed/embryo1/Pos0` is a single
stage position with 16 z-planes. There is nothing to stitch and no overlap to
double-count, unlike the `tbxta` pair. `randomseed` is the design the pipeline
produced, optimised from a random seed and targeting notochord; it is **not a
negative control**.

**Which planes the design arm's projection uses.** Ten focus-selected planes,
indices **3-12**, 180 um. Planes **0, 1 and 2 are dropped as out of focus**.
Plane 0 is focused on the dish rather than the embryo and is near-saturated: its
brightfield frame mean is **32678** against **11736** for planes 3-15, and its
off-embryo GFP background is **9474** against about **5180** for the rest of the
stack, a ratio of 1.83x. An earlier rendering kept those planes, and the maximum
projection carried their background across the whole frame. That handed this arm a
**+3410 count** GFP background offset over `tbxta`, 34% of the display span in
force for that rendering, which reads as a brighter and hazier arm. It was one bad
plane. On in-focus planes the two arms' off-embryo GFP backgrounds agree to
**2.3%**.

**The design arm uses the same display range as the tbxta figures.** GFP `vmin`
5571 and `vmax` 12721, brightfield `vmin` 3271 and `vmax` 29364, pooled once
across all three fields of view and applied unchanged to both arms. The two arms
are therefore directly comparable **as renderings**, and a brightness difference
between the two GFP figures is a difference in the data rather than in the
rendering. It is **not** an enhancer comparison: the two constructs differ on
three axes — element species, element length and promoter architecture — so the
arms themselves are not matched. See the correction below.
`05_qc_render.py` recomputes the pooled range and raises if any shared-mode panel
deviates from it.

**What the design arm shows.** GFP is **axially localized** along the dorsal
trunk, a punctate line running from behind the head towards the tail. The p99.9
values, **12392** for the positive control against **9713** for `randomseed`, describe
the rendering and the acquisition. They are **not** an enhancer comparison: under Tol2
they carry the two embryos' integration sites and copy numbers, and the two arms also
differ on three axes — element species, element length and promoter architecture
(see the correction below). The brightfield panel carries the morphology the GFP
panel is read against: head to the left, yolk mid-frame, somite striation along
the trunk.

## The V1 panels, and why they support an acquisition comparison the Leica batch does not

The six `v1_*` figures come from the 2026-08-10 **Micro-Manager** acquisition, the
one mirrored into `results/`. They are cropped to a single common box, 2402 x 1522
px before downsampling, with each embryo centred, so they tile without resizing.
Nothing is drawn on the pixels.

These two arms **are** directly comparable **as acquisitions**, and the panels
carry one display range across both: brightfield 3548-25291, fluorescence 26-3885. One rig, one session,
one objective; exposure identical at 10 ms brightfield and 500 ms mNeonGreen,
verified across all 76 frame-metadata blocks; binning 1; and matched 10-plane
projection windows so neither arm collects more depth. On that shared range tbxta
carries a bright punctate line along the dorsal trunk and random-seed is dimmer
and more diffuse. That difference is in the data rather than the rendering.

It is still not an enhancer comparison. The two constructs differ on three axes —
element species, element length and promoter architecture — and under Tol2 they
also carry different integration sites and copy numbers, so the brightness gap
has at least five candidate causes before enhancer strength is one of them. See
the correction below.

This is the opposite of the Leica `.lif` batch, where zero of sixteen fluorescence
classes spanned more than one construct and the file supported exactly one
two-specimen comparison.

Two geometry notes. The tbxta panel is `Pos0` and `Pos1` joined at the measured
768-row, -16-column offset; the two positions are one embryo, never two samples.
The stitch is assembled in the as-acquired frame and oriented afterwards, because
`rot90` swaps the axes and a row offset becomes a column offset — doing it the
other way round put the tiles side by side and produced a two-embryo composite on
the first attempt. Panels smaller than the common box are padded at their own
empty-field level, 15% on tbxta and none on random-seed; the box is wider than the
tbxta frame because the random-seed embryo is more extended, and padding was
preferred over clipping it or rescaling panels against each other.

Fluorescence in these panels has had a smooth background removed, so they show
contrast rather than absolute level and must not be measured.

## What these images support, and what they do not

The imaging is sound. Exposure and binning match across arms — `BF_fluor_path`
10 ms, `GFP` 500 ms, binning 1, verified across all 76 frame-metadata blocks — and
on in-focus planes the two arms' off-embryo GFP backgrounds agree to 2.3%. Both
arms show **axially localized** GFP, and the positive control reaches a higher
peak (p99.9 12392 against 9713).

Five limits bound any claim from this batch, and none can be fixed by more
analysis:

1. **N=1 embryo per arm.** The two `tbxta` fields share 62% of their pixels, so
   they are never averaged, never quoted as n=2, and a difference between them is
   a depth difference — they cover different z ranges.
2. **No negative control**, so there is no measured GFP floor. Background is
   camera offset plus stray light, not a biological baseline.
3. **Tol2 random integration and mosaic copy number.** Integration site is random and
   copy number varies per embryo and per cell, so absolute GFP is not a property of the
   construct at all. See "What Tol2 lets these images test" above. Only a within-embryo
   target-to-off-target ratio divides these factors out.
4. **Stage may not be matched.** The `randomseed` embryo looks more developed than
   the `tbxta` pair. That is an observation, not a measurement.
5. **The two `tbxta` fields clip the embryo; the `randomseed` field does not.** At
   0.731 um/px a frame spans 1.50 x 1.79 mm. A *curled* embryo fits inside that,
   and the `randomseed` embryo does — its mask clears every frame edge by at least
   148 px. Both `tbxta` fields run to within 36 px of an edge, the bottom on `Pos0`
   and the top on `Pos1`, which is why they were stitched. For those two, any
   `fraction_*` measurement is a fraction of the *visible* region, not of the whole
   structure.

   An earlier version of this file said the embryo was clipped in **every** frame,
   reasoning that a 2-3 dpf embryo is longer than 1.79 mm. That is true of arc
   length and irrelevant to a curled animal's footprint. The `frame_edge` gaps in
   `orientation.json` are the evidence and they say otherwise for `randomseed`.

**No scale bar appears anywhere.** The acquisition reports 0.14 um/px, which is a
stale Micro-Manager preset: it would put the frame at 287 x 343 um, smaller than
the embryo plainly inside it. The lateral calibration used here, **0.731 um/px,
about 4.72x**, is inferred from the tile geometry above against the camera's
3.45 um sensor pitch (FLIR Oryx ORX-10G-51S5M, Sony IMX250). Confirm the objective
against a stage micrometer before publishing any distance.

**Dorsoventral orientation is unconfirmed.** The automatic heuristic scored below
its own threshold on all three fields, so head-left/tail-right/dorsal-up rests on
reading somite striation and eye position off the images. The stitched view puts
the eyes clearly at the left, which corroborates the anterior call; dorsal still
needs a person. `orientation.json` on scratch carries `human_confirmed: false`.

**Quantification is blocked, and the specificity metric now says so by measurement.**
`scripts/wetlab_validation/08_specificity.py` computes the within-embryo log ratio
`L = ln[(target - background) / (off_target - background)]` behind sixteen validity
gates. It ran on all 23 imaged series across both rigs and **returned no value**: every
row of `specificity/specificity.csv` on scratch carries `value_status=REFUSED` and an
empty `L`. That refusal is the intended behaviour of the gates.

Three blockers are fixable at the bench and in the masks. No hand-drawn target mask
exists, so `mask_provenance` and `two_drawers` fail on 23 of 23 series. The region
definition also moves the answer more than the enhancer does: `region_stability` exceeds
its 0.166 log tolerance on 18 of 23 series, and on 12 of 23 after dropping the
`downsample_step` sweep settings that the module's own `specimen_mask` gate rejects.
Shading correction was off on all 20 Leica series, so this assay requires flat-fielding
first.

Two blockers are structural and no acquisition fixes them. Only three designs were
imaged, and two of those three are predicted tied at 0.009 log units apart, a 0.9% ratio
difference that no imaging assay resolves. Across the six notochord designs, Spearman rho
between T and log_gap is 0.928, so this panel cannot separate the two hypotheses even in
principle. Details and the full gate accounting are in `c03-negative-result.md`.

An earlier version of this paragraph said the automatic region "does not contain the GFP
it claims to localise". Withdraw that phrasing. The enrichment figures behind it counted
bright pixels over the whole specimen including the yolk, while the region partitions the
axial trunk only. Renormalised over the axial trunk the region reads enriched, at 1.275x
and 1.590x on the two series that phrase came from. The region stays retired on
`region_stability` and `band_area_share`, which do not depend on that denominator.

## Correction: the two V1 arms are not architecture-matched

The two arms differ in **promoter architecture as well as enhancer**, so a brightness
or specificity difference between them confounds the two variables. Established
2026-08-19 by reading the GenScript plasmid maps (order `U1351696G0`, on Drive,
copied to `agenticCRE-validation/constructs/`).

| arm | insert | element | promoter |
|---|--:|---|---|
| `randomseed` | 329 bp | 200 bp synthetic design | 129 bp mouse beta-globin minP |
| `tbxta` (embryo3) | **1049 bp** | 1049 bp zebrafish genomic, `chr19:14,191,517-14,192,565` | **none** — runs straight into the ATG |

The design's 200 bp matches `analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta`
exactly, and the 129 bp flank is byte-identical to `data/minimal_promoters.fa:beta_globin_min`.

**The arms differ on three axes, not two.** Beyond promoter architecture, the control's
element is **5.2x the design's length** (1049 against 200 bp) and is genomic rather than
synthetic: it covers 973 bp upstream of the `tbxta` TSS plus 76 bp into the gene body, on
the minus strand. Established 2026-08-22 — `-1`'s GenBank `Insert Sequence` feature is
mis-annotated, so the span had to be reconstructed and then verified against GRCz11
(full-length 100% identity, boundaries pinned to the base). See
`construct-md5-reference.md`.

This widens the confound rather than changing its direction. A promoter difference alone
might be argued to scale both arms similarly; a 5.2x difference in element length, on top
of synthetic-versus-genomic, removes any basis for treating the control as a yardstick. It
does not touch the assay-validity conclusion below.

**Which tbxta construct embryo3 received is an inference, not a record.** Two tbxta
constructs were injected on 2026-08-10: `1_55_attB_1tbxta` (no minimal promoter) and
`3_56_attB_Hs_T3_tbxta` (409 bp element plus the same minimal promoter, and therefore
architecture-matched to the design). The folder is named `tbxta`, `curation.csv` maps
that slug to `1_55_attB_1tbxta`, and the Leica file from the same session names its
`3_56` series `HS_T3` — so the convention discriminates the two and this one is `1_55`.
No construct identifier appears anywhere in the imaging metadata: `comments.txt` is
empty in both folders and the Summary carries only `Prefix`, `UserName` and
`ComputerName`.

**What the panels still support.** The confound is not symmetric in what it costs.
The assay-validity conclusion survives intact and needs no architecture match: GFP in
notochord at all proves the rig, the reporter and the injection worked. So these panels
are publishable as *the pipeline's design drives notochord fluorescence, shown alongside
a working positive control*. What dies is every cross-arm magnitude. That is a narrower
retraction than dropping the panels, and the distinction is worth holding onto — a
caption that states the supportable claim is better than one that only lists what cannot
be said.

**What this changes.** Earlier text here said the visible difference between the arms
"is in the data rather than the rendering". That is true of the rendering and is not
enough: the difference is in the data, and the data confounds enhancer with promoter.
The tbxta arm remains a valid **assay-validity gate** — notochord fluorescence appears,
so the rig and the reporter work — and it is **not a yardstick the design can be scaled
against**. Do not report a tbxta-to-randomseed ratio as an enhancer comparison. The
within-embryo specificity ratio of 1.1294 once recorded for tbxta is **withdrawn** on a
second ground: it came from the automatic geometric region that `08_specificity.py` has
since retired, and that module now refuses to emit a value for this series.

**The architecture-matched control exists and was imaged**, as three Leica series
(`HS_T3` at 3.34x, `HS_T3_mounted-6.3x-001` and `-002` at 6.514x). Two caveats before
using it: those are Leica while the design arm here is Micro-Manager, so that pairing is
a cross-rig comparison with 1.98x more fluorescence exposure on the Leica side; and the
tracker scores `HS_T3` at one GFP-positive embryo. Putting both arms on one rig in one
session is what would fix this.

## Acquisition date: the folder names are the collection date, not the imaging date

Every folder and file in this batch is prefixed `20260810`. The Micro-Manager
`Summary.StartTime` says the images were taken on **2026-08-12**, at 14:59:17 -0700
(tbxta, both positions) and 15:09:06 -0700 (randomseed). The Leica `.lif` in the same
2026-08-10 folder was written 2026-08-12 14:35. The prefix is the egg-collection and
injection date; imaging happened two days later.

Injection is at the 1-cell stage, so the embryos were **about 48 to 53 hpf** at
acquisition, the range reflecting an injection hour that is not recorded anywhere.
Earlier text in this project described them as "2-3 dpf"; that was inferred from
morphology, not read from a record, and this timestamp-based figure supersedes it.
`manifest.csv` still has no staged-age column.

## Pipeline

`scripts/wetlab_validation/`, run in order:

| Script | Stage |
|---|---|
| `_io.py` | shared discovery, OME-TIFF header probe, Micro-Manager metadata parse |
| `01_probe.py` | manifest, exposure and channel-role gates |
| `02_to_zarr.py` | multiscale OME-Zarr, self-verifying against the source |
| `03_serve.py` | browser viewer over an SSH tunnel |
| `04_orient.py` | orientation transform, recorded not baked into pixels |
| `05_qc_render.py` | contact sheets and per-panel exports |
| `06_quantify.py` | region measurement and the mask-validity gate |
| `07_render_lif.py` | Leica `.lif` panels, acquisition classes and gates |
| `08_specificity.py` | within-embryo log ratio `L`, sixteen validity gates, refuses by default |

Environment: `module load anaconda; conda activate viscy`.

## Regenerating

Heavy and regenerable data stays on scratch, gitignored:

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/
├── raw/      rclone mirror of the Drive folder, read-only after checksum
├── zarr/     OME-Zarr stores
├── qc/       contact sheets, orientation proposals, panels/ (48 full-resolution)
├── quant/    masks to correct, measurements, proposal overlays
├── specificity/  within-embryo log ratio, gate verdicts, region sweep
└── manifest.csv, orientation.json
```

```bash
BASE=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation
python scripts/wetlab_validation/01_probe.py      --raw-root $BASE/raw --out $BASE/manifest.csv
python scripts/wetlab_validation/02_to_zarr.py    --manifest $BASE/manifest.csv
python scripts/wetlab_validation/04_orient.py     --base $BASE
python scripts/wetlab_validation/05_qc_render.py  --base $BASE
python scripts/wetlab_validation/06_quantify.py   --base $BASE
python scripts/wetlab_validation/08_specificity.py --base $BASE
```

Re-fetching the source needs a live Google Drive token
(`rclone config reconnect remote:`), then a copy addressing the folder by ID with
`team_drive` blanked — the configured remote is otherwise pinned to a different
shared drive.
