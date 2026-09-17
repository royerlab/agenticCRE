# Retrospective: the first wet-lab imaging sprint (2026-08-10 batch)

**Scope.** The wet-lab collaborators injected six synthetic notochord enhancers into
zebrafish, raised the embryos, and imaged two of them on a Micro-Manager rig plus
twenty Leica `.lif` series. This sprint took that Google Drive folder to twelve
committed figures and three presentation panels. Branch `wetlab/validation-imaging`,
7 commits, 20,642 lines under `scripts/wetlab_validation/`. PR #265 merged to main
mid-sprint.

**Method.** Written from the artifacts, not from session memory. Every number below
was re-measured or re-read at the cited file and line on 2026-08-19. Where I could
not reproduce a claim, I say so.

---

## Headline conclusions

**1. Nobody characterised the camera, and it was not linear.** The active camera
wrote `Gamma: 0.8000` with `Gamma Enabled: 1` into every frame-metadata block the
pipeline parsed. I recover the same exponent from the pixel data independently.
Every intensity ratio the project produced sits on non-linear data. No code test
could have found this.

**2. The transform reached the fluorescence channel.** This is the part that
matters and it was previously recorded as undecidable. It is decidable, and the
answer is bad.

**3. The join that tests the paper's claim was never made.** No artifact placed a
predicted design score beside a wet-lab outcome. Made below, date-matched: the
top-predicted design scores 7.0% GFP-positive and the fourth-predicted scores
34.3%. The predicted order is reversed.

**4. The dominant software defect class was fixed seven times at seven sites and
never once as an enforced invariant.** It is still live on the branch tip. I
reproduced it.

**5. Gamma is monotonic, so it does not void everything.** A monotonic transform
preserves presence and pixel ordering. It destroys ratios, background subtraction
and every specificity number. The assay-validity claim survives. Every magnitude
claim dies.

---

## What went right

These are worth keeping, and I verified each by reading the artifact.

**Gates that withheld output rather than emitting a plausible wrong number.** Six
of forty Leica classes were REFUSED and their panels withheld (2 PAIR, 32 SOLO, 6
REFUSED). `06_quantify.py` leaves `specificity_ratio_*` empty on `tbxta/Pos1`
because the automatic notochord region covers 2.6% of the embryo and holds 0.1% of
the bright pixels, depleted 37.2x. A number that does not describe the notochord
never reached a column someone would later plot. Commit `9bda457` blocked stage 6
behind a human-drawn mask for the same reason: "a number that is definitionally
wrong should not reach a column someone later plots."

**The mask-validity gate runs one way only.** From `quant/README.md`: "Defining a
region from GFP and then measuring GFP inside it manufactures the result; testing a
brightfield region against GFP can only *falsify* it. Passing proves nothing."
`--core-fraction` is barred from being tuned until the gate passes. That is the
correct epistemics of a specificity assay.

**Adversarial mutation testing found four high-severity defects that 24 passing
self-tests did not.** Two would have republished refused classes as PAIR with
panels on disk. Commit `933ba1f` records each fix with a test watched failing
against the pre-fix behaviour. The verdict tally and the three refused classes are
byte-identical before and after every fix, so the commit changed enforcement and
not policy. That last check is the one that makes the claim credible.

**Source-scanning guards that plant a positive.** `07_render_lif.py:4086`
`test_no_deletion_anywhere_in_source` scans the module for deletion calls, then
plants `shutil.rmtree` into synthetic source and asserts the scanner catches it,
splitting the literal so the fixture does not trip the scanner under test. This is
the correct answer to a check that constrains its input: drive it with an input it
must reject, in the same function that asserts it accepts the honest one.

**A gate registry discovered from the module namespace.**
`defined_gate_functions():1565` reads `globals()` and requires three readings of
the gate set to agree. Its docstring explains why the helper must not itself carry
the `gate_` prefix: a helper wearing the prefix would discover itself, and the fix
would become an exclusion list, which is the pattern it replaces. That reasoning
generalises.

**Docstrings that state their own blind spots.** `gate_clip_ceiling:786-802` gives
the measured honest maximum (0.001000 over 40 panels), the chosen limit (0.0015),
and then the four values the inversion actually produces: 0.017993, 0.001878,
0.001160 and 0.001006. It states that the gate fires on the first two and misses
the other two, whose members nearly tie, and that lowering the limit to catch a
near-tie would put it within a few counts of honest output. It says plainly that
the pinning test, not the gate, holds the rule unconditionally. A guard that
documents its own insufficiency this precisely is rare.

**The negative control was found in a spreadsheet nobody had parsed.** `_tracker.py`
reads the lab tracker and refuses to coerce `'x'` in the `n GFP` column to `0`,
because that turns "not scored" into "no expression". That single parsing decision
surfaced two facts worth more than the rendering stack: `EKW #077` is a
reporter-free negative control scored 0 GFP-positive of 64 healthy embryos on
2026-08-12, and `noto16c03foxa2` is the highest-scoring construct in the project at
12 of 35 and had never been curated forward.

**Refusal to comment on the Leica cross-construct comparison.**
`post-processed/COMPARABILITY.md` states that 16 fluorescence classes over 20
series cover zero constructs in common, then names the one-step fix. The whole
441 MB file supports exactly one two-specimen comparison. That is the right answer
to a bad batch and almost nobody writes it down.

**Nothing deletes.** `raw/` is mode `dr-xr-sr-x`. `orientation.json.bak-1301` and
`_stale_first_run/` are still present. Commit `b36f7bd` renamed `edf_all` to
`edf_clean` and reported the old panels as stale on stdout rather than removing
them.

**False provenance was found and closed twice.** `orientation.json` had recorded
`review: "confirmed"` and figures were titled `HUMAN OVERRIDE` when no human had
looked. `assay_gate.json` had carried `mask_confidence: "human-corrected"` on the
same basis. Both now read honestly: `human_confirmed: false` and
`mask_confidence: "low"`. The word "human" is gated behind explicit
`--mask-provenance human --reviewed-by <name>`.

---

## What went wrong

### 1. The camera was never characterised, and it is not linear

`Core-Camera` is `Oryx ORX-10G-51S5M-1`. In every frame-metadata block of both
Micro-Manager acquisitions that camera reads:

```
"Oryx ORX-10G-51S5M-1-Gamma":         "0.8000"
"Oryx ORX-10G-51S5M-1-Gamma Enabled": "1"
"Oryx ORX-10G-51S5M-1-Gain Auto":     "Continuous"
```

A second Oryx is loaded in the same config and reads `Gamma 0.0000`,
`Gamma Enabled 0`, `Gain Auto Off`. The linear camera is the inactive one.

I confirmed the transform in the pixels, independently of the metadata. For
`y = k·x^g` on a uniformly quantised sensor, the gap between adjacent occupied
levels scales as `x^(g-1)`, so a falling gap means `g < 1`. Fitting log gap against
log level over densely occupied levels:

| acquisition | channel | slope | implied `g` |
|---|---|---|---|
| randomseed/Pos0 | brightfield | -0.210 | 0.790 |
| tbxta/Pos1 | brightfield | -0.195 | 0.805 |
| randomseed/Pos0 | fluorescence | -0.113 | 0.887 |
| tbxta/Pos1 | fluorescence | -0.161 | 0.839 |

Brightfield brackets the recorded 0.8000. **Both fluorescence channels are also
non-linear.** A previous reading of this evidence concluded the fluorescence
histogram was too sparse to fit and that a bench test was needed. Filtering to
densely occupied levels resolves it: the fluorescence slopes are -0.113 and -0.161
against 0.000 for a linear control.

I mutation-tested my own estimator before trusting it, which is the sprint's own
lesson applied to the retrospective:

| input | slope | expected |
|---|---|---|
| synthetic 12-bit linear frame, step 16 | 0.000 | 0 |
| planted `g = 0.80` | -0.250 | negative |
| planted `g = 1.25` | +0.200 | positive |

The estimator returns exactly zero on linear data and recovers direction in both
directions, so a non-zero slope on the real frames is not an artifact of the
method. The exact exponent is method-sensitive: without the density filter my first
pass returned -0.060 on one frame. The direction and the presence are stable; treat
the exponent as approximate until a bench measurement replaces it.

**What this costs.** `specificity_ratio` is not a ratio of photon counts.
Subtracting a scalar background after a power law does not subtract a background.
The distortion is small near unity and large away from it: 1.1294 becomes about
1.15, and 37.2x becomes about 66x. `Gain Auto: Continuous` is worse in kind than
gamma, because it means the sensor gain was free to move between frames.

**Why no test could catch it.** `01_probe.py:334` `check_exposure_binning_gate`
reads exposure and binning out of a metadata block that also contains
`Gamma Enabled: 1` on the same property list, and does not look. `grep` finds no
`gamma`, `gain` or `bit_depth` check anywhere on the Micro-Manager side. The
pipeline gates hard on every setting the acquisition software names and not at all
on whether pixel value is a linear function of photons. Matching settings is
necessary. A linearity and offset calibration is what makes an intensity comparison
sufficient, and none exists in this project.

One related finding: the Micro-Manager config was live for the wrong objective.
`CRISPAFocus:P:34-Objective NA` reads `1.1988` and `PixelSizeUm` reads `0.14`,
which together describe a roughly 25x water-immersion lens, while the embryos were
shot at about 4.72x. That single fact explains the stale pixel size, the
0.14-against-0.731 puzzle, and plane 0 being focused on the dish, since CRISP
locked on the coverglass. No nosepiece device is present for Micro-Manager to
notice the mismatch.

### 2. The join was never made

`grep -rn "log_gap\|target_mean\|predicted"` across the whole scratch tree and the
analysis README returns nothing. Twelve figures, roughly 25 READMEs, and no
artifact places a predicted score beside a wet-lab outcome. The paper claims the
pipeline's designs work. Nothing produced this sprint tests that.

Both inputs were on disk the whole time.
`analysis/scaffold-campaigns/sequences/notochord_ranked.csv` carries predicted
target mean and log gap for every imaged construct. `curation.csv` carries the
by-eye counts. Joined on construct slug, restricted to **2026-08-10**, the one date
on which every arm was scored:

| construct | predicted T | log gap | in-silico rank | GFP+/healthy | rate |
|---|---|---|---|---|---|
| `ISM_random_seed_42` (`randomseed`) | 1.1187 | 1.7247 | 1 of 6 | 3/43 | 7.0% |
| `ISM_NOTO16_C02_noto_v2` (`noto16c02`) | 1.0583 | 1.7164 | 3 | `0-1`/25 | withheld |
| `ISM_NOTO16_C03_foxa2` (`noto16c03foxa2`) | 1.0309 | 1.5592 | 4 | 12/35 | 34.3% |
| `1_55_attB_1tbxta` control, no minimal promoter | — | — | — | 2/13 | 15.4% |
| `3_56_attB_Hs_T3_tbxta` control, with minimal promoter | — | — | — | 1/15 | 6.7% |
| `EKW WT` negative control | — | — | — | `x`/24 | **not scored** |

The predicted order is reversed over the three scored designs. With n=3 that is not
a statistic. It is the only in-vivo readout the project has.

**Date matters, and an earlier version of this table got it wrong.** `c03` was
scored on 2026-08-10 only. Pooling both dates for `randomseed` (3/65) and `tbxta`
(6/37) against a single-date `c03` compares across injection rounds. The reversal
survives date-matching, so the conclusion holds and the pooled table does not. On
2026-08-12 the same arms read `tbxta` 4/24, `randomseed` 0/22, `noto16c02` 0/8. The
arm the sprint spent days rendering scored zero by eye on the later round, and no
document mentions it.

**There is no date-matched floor.** The 0/64 wild-type result is `EKW #077` on
2026-08-12. On 2026-08-10 the wild-type row is `EKW WT` and its `n GFP` cell reads
`x`, not scored. So the date that carries the rank reversal carries no by-eye
floor either. Any supplementary table must say this.

**The experiment could not have produced a correlation.** Predicted T over the
three imaged designs spans 1.0309 to 1.1187, which is 8.5%. Over the whole
six-design campaign it spans 1.40x. `ISM_random_seed_42` and `ISM_random_seed_777`
are byte-identical over 200 bp, verified against
`notochord_final_sequences.fasta`: 6 records, 5 unique sequences. All six share the
same worst off-target (floor plate). ~~and Polygraph naturalness 0.922 to 0.924~~
**The naturalness range is struck 2026-09-17 and was never evidence for this
argument.** The pre-fix polygraph scorer returned a near-constant around 0.92
whatever it was given, so a tight naturalness range across six designs is what you
would see if the designs were near-identical *and* what you would see if they were
wildly different. It cannot distinguish the two, so it supports nothing here. Six
constructs that are effectively five, spanning 1.40x on the predictor, leave that
predictor almost no range to be right or wrong over, so the batch has little power to
test it. How little depends on the imaging noise, which this batch never measured.
**Narrowed 2026-09-17.** This paragraph previously said the batch could not test the
predictor at all, however well it was imaged. Neither the duplicate nor the 1.40x span
establishes that, so the impossibility claim is withdrawn and the low-power claim
replaces it. Both rest on the two measurements that remain: 5 unique sequences in 6
records, and a 1.40x span in T. This is a design-of-experiment failure
at the campaign stage, and the sprint inherited it without noticing.

### 3. The dominant software defect class is still live

The class is a check that constrains its input rather than its rule. It was
repaired at seven sites and never named as an invariant, so it could not travel.

**Reproduced.** `gates_wired_into(source, fn)` is called exactly once, at
`07_render_lif.py:3087`, with `"build_class_range"`. `build_self_range:992` runs
four gates in an `or` chain and no test reads that wiring. I copied the directory,
deleted `or gate_clip_floor([plane], [stats], vmin, vmax)`, and ran
`python 07_render_lif.py --selftest`: `ALL 29 SELF TESTS PASSED`, exit 0. Baseline
is also 29/29, so the mutation survives. `build_self_range`'s own docstring says it
serves "SOLO panels and the members of a REFUSED class", and the published tally is
2 PAIR, 32 SOLO, 6 REFUSED, so **38 of 40 classes take the unguarded path**. The
commit says the gates "are now discovered from the module namespace". They are
discovered for the minority path.

**`range_readback_check` is a hardcoded literal.** `07_render_lif.py:5064` writes
`"range_readback_check": "passed"`. All 40 panel entries across the 20 published
`panel_metadata.json` files carry `"passed"`, matching the 40 PNGs on disk.
`check_shared_ranges:1056` filters to `contrast_mode == "shared"` and returns early
otherwise, so SOLO panels are never read back; the claim is true for the 2 PAIR
classes only. Line 2584 prints it into each README with the clause "read off the
panel's own `Normalize`" attached. This is the exact defect the sprint recorded as
caught.

**`mutation_test_record()` drifted inside a single commit.** Defined at 4420,
injected into the manifest at 5338, present in 20 published JSON files. Its G5 row
reads `"a 200x200 bright square pasted into one member"`. The fixture is `side = 28`
at line 3639, and the docstring above it explains that a large object becomes the
p99.9 bulk itself and that a first version of the fixture did exactly that. The
published record describes the retracted fixture and asserts an observation the
mutation could not have produced.

**`_VALUE_PATH_FUNCTIONS:1619` is hand-maintained and is the only input to its own
completeness check.** It omits `gate_clip_ceiling`, the gate added by the same
commit that fixed the gate registry. The cure written at line 1565 was not applied
100 lines earlier in the same file.

**Verification density tracks review attention, not risk.** Test counts by file:
`07_render_lif.py` 29, `run_pipeline.py` 16, `05_qc_render.py` 6, `04_orient.py` 2,
`06_quantify.py` **0**. `06_quantify.py` is 2354 lines and produces every
quantitative claim the project made, including the notochord ratios and the
mask-validity gate. `grep -cE "^def (check|verify|assert)"` returns 0. The two
files that produced retracted numbers hold two tests between them. A practice that
scales with attention leaves the file nobody looked at uncovered, and here that was
the file holding all the numbers.

**None of the self-tests are reachable from CI.** `grep -rn selftest` over
`Makefile`, `.github/`, `.pre-commit-config.yaml` and `pyproject.toml` returns
nothing. `pyproject.toml` sets `testpaths = ["tests"]` and no file under `tests/`
names wetlab. The CI job installs on `ubuntu-latest` without `tifffile`, `readlif`
or `openpyxl`, so it could not import these scripts if it tried. The sprint's
verification apparatus runs only when somebody types a flag.

### 4. A third false-provenance site is live, in a published figure title

`05_qc_render.py:187` hardcodes:

```python
ROLE_OF_ARM = {
    "tbxta":      "POSITIVE CONTROL (known notochord driver)",
    "randomseed": "DESIGN UNDER TEST (optimised from a random seed)",
}
```

It is written into panel titles at line 936 and into `panel_index.csv` at 2015.
Every row of `curation.csv` reads `role: unconfirmed`, `role_confirmed: false`,
`role_source: tracker_silent`. The fallback string is "role not recorded in the
manifest", which misstates the manifest: the manifest records the role as
unconfirmed. This is the same class as `review: "confirmed"` and
`mask_confidence: "human-corrected"`, it is burned into the deliverable, and the
sprint graded false provenance as found and closed.

### 5. Retraction debt: claims reach disk faster than they leave it

Generation is templated and retraction is manual, so corrections do not propagate.

- The withdrawn cross-rig inverse-square argument survives at
  `presentation_panels/c02_batch/README.md:62` and `:268`, and
  `presentation_panels/clean/README.md:54`.
- `presentation_panels/_overview/c03_vs_tbxta_matched_mag_shared.png` renders the
  comparison stage 7 later refused. It keeps the most inviting filename in the
  directory and carries no retraction.
- `presentation_panels/tophat_r110/` has **no README** and its
  `tophat_r110_index.csv` publishes `ratio_baseline` and `ratio_tophat` per panel
  from an unstable ROI: `yolk_radius_px` is 481 (tbxta), 498 (randomseed) and 116
  (c02). At 0.731 um/px, 481 px is a 352 um yolk radius, which is not physical, and
  it sits 4x from the c02 value on a comparable specimen. Those ratios reached a
  manager's presentation.
- `mutantA-g3-unwired/` (157 MB, 22 panel directories) and
  `verify-20260817-postfix/` (156 MB) sit in the data root. **`mutantA-g3-unwired/`
  carries its own `COMPARABILITY.md` and `INDEX.md`.** A knowingly broken build
  produced a full set of authoritative-looking index documents beside the real
  ones, under a name only its author can decode, in no index.

### 6. The `rmtree` incident: two structural causes, one still open

A subagent pruning packages parsed `dist-info/RECORD`, hit a `..`-relative entry,
resolved it to `pylibs/..` which was the data root, and called `shutil.rmtree`.
Lustre has no snapshots and no trash. Actual loss was zero because the transfer had
not run yet, which is timing and not design.

Two fixes were reported. One landed: the install directory
`agenticCRE-validation-pylibs` now exists as a sibling of the data root and every
documented `PYTHONPATH` points at it. **The child directory also still exists**:
`/hpc/scratch/.../agenticCRE-validation/pylibs`, dated Aug 14, holding
`neuroglancer` and `neuroglancer-2.41.2.dist-info`. The `..`-relative geometry that
reached `rmtree` is on disk today with a `RECORD` file in it. Under a never-delete
rule that is defensible; grading the incident closed is not.

The deeper cause is permissions. `raw/` is correctly `dr-xr-sr-x`. `raw_lif/` is
`drwxr-sr-x`, owner-writable, today. No analysis process should hold write
capability over raw data, and a Python path check is the wrong layer to enforce
that.

The related path-guard bug is real and fixed: the guard inspected only the output
root's last path component, so any subdirectory of `raw/` was accepted, reproduced
by writing 8 PNGs into a fake raw tree.

---

## The orchestrator's five self-corrections

All five were caught and corrected mid-sprint by the orchestrator itself. They are
process data. The pattern in them is one thing: a number was inferred from a
convenient proxy instead of measured, and the proxy was never checked against a
second route.

1. **Objective estimated at 10x / 0.345 um/px from a yolk diameter.** Tile geometry
   gives about 4.72x / 0.731 um/px. An independent reviewer made the same class of
   error from the same ruler and retracted it too. The yolk was never a valid
   ruler on this data.
2. **A stitch built with the offset sign backwards**, producing two yolks. Then a
   near-retraction of the whole same-embryo finding over a correlation of 0.65,
   before working out that the two positions cover different z ranges and their
   projections are therefore different optical slabs.
3. **"0.1% of hot pixels in the notochord mask" reported from a mask version that
   had already been replaced.** The current mask holds 35%.
4. **Argued that photons per pixel scale as the inverse square of magnification
   across two rigs that do not share a sensor pitch** (Leica 6.5 um, FLIR 3.45 um).
   Sampled area per pixel is matched to 7.6%. Withdrawn. The confound that does
   apply is exposure, 987.7 ms against 500 ms, 1.98x.
5. **Cross-panel notochord-to-halo ratios reported from an unstable yolk ROI.** The
   largest inscribed circle gave 116 px in one run and 211 px in another for the
   same specimen.

Two process failures beside those: files written into a directory another running
agent owned, and a caveat-free three-panel slide figure that a verifier correctly
refused.

**What the count means.** Five self-corrections in one sprint is a working
correction loop and an expensive one. The cost is retraction debt, measured in
section 5: three live copies of the withdrawn inverse-square argument, one live
false-provenance site, one invalid figure with the most inviting filename in its
directory, and two unindexed 157 MB mutant output trees. The loop catches claims.
Nothing removes them.

**The escalation that should have stopped earlier.** A three-round adversarial
escalation on four high-severity defects drove attack cost from 1 edit to 2 to 4
before the orchestrator stopped and said why. Stopping at 4 and explaining was
correct. Starting round three was not: attack cost rising 1 to 2 to 4 is the signal
that the gate is adequate and the adversary has become the cost driver.

---

## Disagreements, and where I come down

**Numerical aperture as a gate key and as a causal explanation.** Settled against
using it. The `.lif` metadata reports NA spanning 5.75x, and commit `933ba1f`
attributes a 2.13x signal difference between `c03-1/2` and `c03-3/4` to it. The
field is not a measured aperture. Across all 20 series:
`ObjectiveNumber` = `10450030`, a single value; `IrisValue` = `100`, a single
value; `ApertureDiaphragmValue` = `-1`, unset; and `ObjectiveName` takes 8 values
that are all the same 2x objective with a different NA printed after the slash
(`2x/0.05` through `2x/0.19`). `tbxta_image003` reads NA 0.29899 and
`tbxta_image004` reads 0.073382, both at magnification 10.237, which is 4.07x apart
with nothing physical changed. NA does not even track magnification monotonically:
2.473x gives 0.108885 while 1.889x gives 0.158454. The field is a zoom-dependent
derived estimate that LAS X writes per acquisition. `07_render_lif.py:193` puts it
in the exact-match class key and lines 1909-1921 compute an NA-squared prediction
from it. **The refusal survives; its stated reason does not.** The honest reason is
that the transfer factor between zoom settings was never established, which
`not_established` already says. Drop NA from the class key or demote it to a
reported attribute, and retract the NA sentence in `933ba1f`.

**Hand-drawing the notochord masks.** Do not. `quant/README.md` frames the failure
as a masking problem and calls the fix "a short job". Widefield axial resolution is
about `2λn/NA²`, so at the Leica's 0.164 NA and 520 nm that is roughly 41 um. The
notochord is 30 to 40 um across at 2 dpf with the neural tube immediately dorsal,
centre to centre well inside 41 um. They sit within one depth of field, so no 2-D
projection separates them whatever the mask. `06_quantify.py` reached this
empirically, recording that the band also contains the neural tube, and then
prescribed the wrong remedy. Drawing the masks converts an honest WITHHELD into a
confident wrong number. One caveat on my own argument: the Micro-Manager rig's true
NA is unrecorded, so the 41 um uses the Leica value as a stand-in. That substitution
is the load-bearing input to this recommendation. The 20 um z-step, by contrast, is
right and sits near Nyquist for that axial resolution.

**Whether the imaging goes into V1.** I split the question, because the two halves
have different answers and gamma decides it. Gamma 0.8 is monotonic, so it
preserves presence and pixel ordering and destroys every ratio. The
**assay-validity panel survives**: fluorescence appears in notochord, so the rig,
the reporter and the injection worked, and that claim needs neither linearity nor
an architecture match between arms. **Every magnitude claim dies**, including the
1.1294 within-embryo specificity ratio and any tbxta-to-randomseed comparison. That
is a narrower retraction than dropping the panels and a wider one than the current
README states, since the README still rests cross-arm brightness on "the difference
is in the data". The difference is in the data, and the data is non-linear and
confounds enhancer with promoter.

**Whether the by-eye counts belong in a supplementary table.** Yes, with the
floor caveat. `00_curate.py:47-53` argues they must never appear in a figure
because there is no exposure, no threshold and no segmentation, and two scorers
would disagree. The reasoning is sound and the conclusion is too strong. Those
counts have n=13 to 43 per arm on 2026-08-10, against n=1 embryo per arm for the
imaging with no measured floor. Labelled as a clutch-level screen, the counts are
the more informative readout. The correct guard is the label. The table must state
that the 0/64 wild-type floor comes from a different date than the c03 count.

**Where the next verification hour goes.** Onto the instrument, then onto
`06_quantify.py`. All five acquisition artifacts and all five orchestrator
self-corrections sit on the input side of the first `tifffile.imread`. Effort split
roughly 100:1 toward code correctness over input correctness, and the defect class
that produced every retraction lives entirely on the input side. More adversarial
verification would harden the half of the system that was not failing. The one
exception is `06_quantify.py`, which produced every number and has zero tests.

**Proportionality.** 20,642 lines for 3 embryos and 20 single-plane Leica series.
Four of the five acquisition artifacts existed only because of optional rendering
ambition: plane 0 contaminated an all-planes projection someone chose to build; the
zero-padding percentile bug came from a uniform-crop decision; the unstable yolk
ROI came from a cross-panel ratio nobody needed. Each fix was correct and each bug
was optional. A plainer deliverable would have had four fewer defects and supported
the same claims. `02_to_zarr.py` (913 lines) duplicates
`iohub convert -i <dir> -o out.zarr -f ometiff -chk`, which was already installed
and runs in 1.9 s per field of view.

---

## The defect that acquisition discipline cannot catch

Added 2026-08-22, after the V1 arms turned out to differ on three axes rather than one.

Most of the action list below is about acquisition: match exposures, image on one rig in one
session, photograph wild-type siblings, turn on shading correction. Those items are real and
they address defects that live in the pictures.

The largest defect in the V1 round does not live in the pictures. The two arms differ in
element species, element length (1049 bp genomic against 200 bp synthetic, 5.2x) and
promoter architecture. That is a property of the plasmids, fixed before anyone touched a
microscope, and **no acquisition discipline could have surfaced it** — a perfectly matched
imaging session on one rig would have produced the same uninterpretable cross-arm
comparison, and would have looked more trustworthy while doing it.

So a pre-flight construct check earns its place on its own terms, not as an appendix to the
rig items:

- Read the plasmid map for every arm before the session, not after the images arrive.
- Record the element length, the element's origin (synthetic or genomic), and whether a
  minimal promoter is present. Those three fields are what the V1 round lacked.
- Where an arm is meant to be a yardstick for another, state which axes are matched. If
  fewer than all of them are, the arm is an assay-validity gate and not a yardstick, and the
  caption has to say so.
- Identify every tube by insert digest with its convention stated, never by nickname.

The general form: a check placed downstream of where a defect enters cannot catch it, however
rigorous the check is. Acquisition rigour was never going to reach a construct-design
mismatch, and reading the plasmid maps a week earlier would have cost an hour.

### Where the checks that worked came from

Worth recording separately, because it points somewhere other than "be more careful".

Five defects in this sprint's verification work shared one shape: a check that reported
something healthy while being blind to the failure that mattered. They were not equally
costly, and the flat count obscures that. Two axes separate them — how long detection took,
and whether a conclusion escaped in the meantime. Three were caught within minutes and left
nothing behind. One published a verdict and needed a retraction that has to stay visible;
that one is the expensive member of the set, and it is expensive because the telemetry that
would have caught it had already been collected and was simply never read.

The instructive part is *what* caught the fast three. Not an audit of the reasoning, and not
anyone rereading their own argument more sceptically. Each was caught by a check built for a
different purpose: a junction test built to locate a boundary caught a reconstruction derived
from the thing it was reconstructing; a mutation built to prove an assertion caught a test
that could not fail; a strand comparison built to confirm two bases caught two correct
readings that contradicted because neither named its frame.

So the transferable practice is to build the incidental check, not to try harder to be right.
A check aimed slightly to the side of the claim catches the class of error that reviewing the
claim head-on does not, because the error and the review share an assumption while the
side-check does not. Observation contributed by the notochord-design session.

## Ranked action list

Ranked by value, not by ease. Items 1 and 2 change what the paper can say. Item 3
is the only one that removes a defect class rather than an instance.

| # | Action | For | Cost |
|---|---|---|---|
| 1 | **Measure camera linearity and dark offset on both rigs.** Set `Gamma Enabled = 0`, `Gain Auto = Off`, `Gain = 0` on `Oryx ORX-10G-51S5M-1` and in the LAS X camera panel. Then 20 closed-shutter frames per exposure for offset and read noise, and a static fluorescent target at 10/20/50/100/200/500/1000 ms for linearity. Require R² > 0.999 and an intercept within 1 count. Until this exists every ratio in the project is provisional. | wet lab | 15 min per rig |
| 2 | **Image the `EKW` wild-type siblings at matched exposure**, same rig, same session, same objective, in the same dish set as at least one design and one control. Without a reporter-free specimen the mNeonGreen autofluorescence floor is unmeasured, which bounds every number the project produced. The clutch existed and was scored 0/64 by eye. It was never imaged. | wet lab | 1 dish, 1 session |
| 3 | **Write the predicted-versus-observed join** as `analysis/wetlab-validation-imaging/join_predicted_vs_observed.py`, reading `notochord_ranked.csv` and `curation.csv`, keyed on `construct_slug`, emitting the table in section 2 with a per-date breakdown and an explicit not-scored marker. Highest-value hour available and nothing in the sprint did it. | PI + engineer | 1 hour |
| 4 | **Make the gates a registry, not two hand-typed tuples.** One module-level `GATES` tuple of `(id, fn, stage, singleton_reason)`. `build_class_range` and `build_self_range` both iterate it. Compute `gates_passed` from the entries that ran instead of the hardcoded list at line 982. Extend `test_every_gate_is_wired_into_the_verdict:3056` over both function names. Re-run the `gate_clip_floor` deletion and confirm it goes red. Apply the same treatment to `_VALUE_PATH_FUNCTIONS:1619` via a registering decorator. | engineer | 2 hours |
| 5 | **Delete every hardcoded status literal.** Have `check_shared_ranges` return the read-back numbers and key the manifest field off that dict, with SOLO panels reading "not run: no shared range to verify". Delete `mutation_test_record()` and the `"mutation_tests"` manifest key; collect each test's own observed lines into `selftest_report.json` and reference it by path and sha256. Fix `ROLE_OF_ARM:187` to read `curation.csv`. Add a pre-commit `pygrep` hook rejecting `"<something>check\|status\|review\|confidence": "passed\|ok\|confirmed\|human-corrected"`. Every legitimate value here is computed, so the rule needs no allowlist. | engineer | 3 hours |
| 6 | **Lock fluorescence exposure across every arm before the first embryo, and turn shading correction on.** `OnlineShadingCorrectionDefinitionState = -1` on all 40 channel blocks while `CanDoOnlineShadingCorrection = 1`. FP exposure already spans 5.748x (171.84 against 987.711 ms) inside one file, which is why zero of 16 fluorescence classes cover two constructs. Keep the raw flat-field reference and correct by division, never by subtracting a Gaussian: uneven epi-illumination is multiplicative. | wet lab | 10 min per zoom per cube |
| 7 | **Retract in place, do not delete.** Move `_overview/c03_vs_tbxta_matched_mag_shared.png` to `_invalid/` with a note citing the NA evidence. Add a README to `tophat_r110/` marking `ratio_baseline` and `ratio_tophat` unusable, with the 481 px yolk radius as the reason. Strike the three live inverse-square sentences. Add READMEs to `mutantA-g3-unwired/` and `verify-20260817-postfix/` naming them mutant and verification output. Start a claim ledger keyed to file and line. | engineer | 2 hours |
| 8 | **Backfill tests on `06_quantify.py`** before any number from it is used again. Three minimum: a planted-mask fixture asserting the validity gate blocks the ratio when the mask holds under 5% of the top 0.5% of fluorescence pixels; a two-view stability regression pinning the 42.7%-against-8.0% instability; and a source scan asserting no region definition reads the fluorescence channel, which is the circularity the commit message promises in prose only. | engineer | 1 day |
| 9 | **Put the self-tests in CI.** Move `scripts/wetlab_validation/` to `src/wetlab_validation/`, rename `_io.py` (the CPython collision is what forced `_load_module` and `_HERE`-relative sibling loading, which is why the tree cannot be copied and why mutation testing had to be done by hand). Move the 29 tests out of `07` and the 16 out of `run_pipeline` into `tests/wetlab_validation/`, keeping every docstring verbatim, since they carry more evidence than the assertions do. Add a `wetlab` optional-dependency group and a CI job. The full `07` suite runs in 3.8 s (measured 2026-08-19), so none of this is expensive to run on every push. | engineer | 1 day |
| 10 | **Fix the collaborator interface.** `curation.provenance.json` records the tracker path with no content hash, no mtime and no download date, and the wet-lab scorer edits a live sheet. Add a sha256 per snapshot. Agree a one-page scoring definition: scorer identity, scope (whole embryo or trunk), and what `0-1` and `x` mean. | PI + wet lab | 1 hour + one conversation |
| 11 | **Move `pylibs/` out of the data root and `chmod a-w raw_lif/`.** An agent-writable install directory must never be a descendant of a data root. Add that line to the project `CLAUDE.md`; no lint can catch it. | engineer | 15 min |
| 12 | **For batch three, choose designs that span the predictor.** Ask the campaign for constructs at T ≈ 0.2, 0.5 and 1.1 with a scrambled-sequence arm, and check for duplicate sequences before synthesis. Six constructs within 1.40x, two of them byte-identical, cannot test a predictor. Also: N ≥ 6 GFP-positive embryos per arm, one stage position each; name `.lif` series by construct, because the 2026-08-12 file uses `Series011` and construct identity is unrecoverable from it. | PI + wet lab | one planning cycle |

---

## What I verified, and what I did not

**Verified by command on 2026-08-19.** Test counts per file. The single
`gates_wired_into` call site and the surviving `gate_clip_floor` deletion (29/29
green, exit 0). The `range_readback_check` literal at 5064 and all 40 `"passed"`
values. The G5 fixture at `side = 28` against the record's `200x200`.
`_VALUE_PATH_FUNCTIONS` omitting `gate_clip_ceiling`. `ROLE_OF_ARM` at
`05_qc_render.py:187`. Camera gamma and gain in the Micro-Manager metadata, and the
same exponent from the pixel quantisation grid on both acquisitions and both
channels, with the estimator driven against linear and planted-gamma controls. The
20-series NA, magnification, exposure, objective number and iris table. The
`notochord_ranked.csv` scores and the 6-record 5-unique FASTA. The `curation.csv`
per-date counts, including `EKW WT` reading `x` on 2026-08-10. The absence of any
`EKW` file under `raw/`, `raw_lif/` or `post-processed/`. Directory permissions on
`raw/`, `raw_lif/` and the surviving `pylibs/`. The missing `tophat_r110/README.md`
and the 481/498/116 px yolk radii. The `mutantA-g3-unwired/` and
`verify-20260817-postfix/` trees and their index documents.

**Not verified.** The 42.7%-against-8.0% notochord mask instability and the 35%
current-mask share are quoted from the record, not re-measured. The
`c03`-fluorescence-is-yolk-coincident finding **I could not locate in any
artifact**; what is on disk is yolk dominance measured on `c02-mounted-8x` at
`presentation_panels/c02_batch/README.md:154-160`, and `c03` exists on disk only at
2.411 to 2.473x where the same document family correctly says tissue cannot be
resolved. Either the finding was made on `c02` and attributed to `c03`, or it was
made on `c03` in a session and never written down. The second is worse: an
unrecorded negative result on the project's best-performing construct. Measure it
or stop repeating it.

**One thing nobody asked.** The curation gate reads the human-exported `edited/`
TIFFs, so `c03` was excluded by a bench-side selection nobody audited. Enumerate
every series in the `.lif` and require a reason for each exclusion, or this recurs
on batch three.
