#!/usr/bin/env python3
"""Within-embryo specificity ratio for Tol2 F0 imaging.

WHAT THIS MEASURES, AND WHY IT IS NOT `T`
=========================================
Under Tol2 random integration the transgene lands at an unpredictable locus, in a
copy number that varies between embryos and, because F0 animals are mosaic,
between cells of one embryo. Absolute fluorescence is therefore not a property of
the construct. It is a property of construct x integration site x copy number x
cell, convolved with exposure, gain and illumination.

A within-embryo ratio of a target region to an off-target region divides all of
that out. Both regions sit in the same embryo under the same optics, so clonal
dose, exposure and gain scale numerator and denominator together. The observable
is

    L = ln[ (F_T - Bhat(x_T)) / (F_O - Bhat(x_O)) ]

with F the MEAN counts over the region and Bhat the local background field
evaluated at that region's own position in the frame.

The model-side quantity that matches L is `log_gap` (target against off-target),
not `T` (target activity). Nothing here joins predicted `T` to an image.

WHAT THIS CANNOT DO ON THE DATA IN HAND
=======================================
Three structural facts, none of which depends on any measurement:

  1. Two of the three imaged designs are predicted tied. `ISM_random_seed_42`
     (log_gap 1.725) and `ISM_NOTO16_C02_noto_v2` (log_gap 1.716) differ by
     0.009 log units, 0.9%. No imaging assay separates that at any n.
  2. With three constructs the only testable proposition is "c03 ranks lowest",
     which carries p = 1/3 under random ordering with a perfect instrument.
  3. Over the six notochord designs Spearman rho(T, log_gap) = 0.943, so this
     panel cannot distinguish the T hypothesis from the log_gap hypothesis even
     in principle.

So this module is built to REFUSE, and refusal is its correct output on this
batch. It reports the reasons instead of a number.

THE ESTIMATOR, AND THE TWO CHOICES THAT DECIDE IT
=================================================
MEAN, NOT A QUANTILE. The ratio divides out clonal dose only because numerator
and denominator are LINEAR in the per-clone dose vector. Write the region mean as
a convex combination of clone doses, c_R = sum_j w_Rj gamma_j with sum_j w_Rj = 1.
Then E[c_R] = E[gamma] for every region, so the ratio is unbiased across
specimens. A quantile is positively homogeneous but not linear: Q90 preferentially
samples high-dose clones, which is the defect of thresholding in smaller degree
and with an unquantified size. A target band whose notochord occupies a tenth of
the band's pixels compresses L by about that factor, and compression biases
toward the null, so L is a LOWER BOUND on specificity. A conservative estimator
with a proven dose cancellation beats a sharper one with an unquantified bias.
`L_q90 = ln[Q90(D over T) / Q50(D over O)]` is computed beside it, pre-registered
as a secondary, labelled biased upward by clonal dose, and never promoted. If the
two disagree in sign, both are refused.

MEAN OF LOGS, NEVER LOG OF POOLED MEANS. Per specimen one L; across specimens the
mean of L. Pixels are never pooled across specimens, and two views of one embryo
are never averaged and never quoted as n=2.

REGIONS COME FROM BRIGHTFIELD, FULL STOP
========================================
Defining a region from fluorescence and then measuring fluorescence inside it
manufactures the result. The fluorescence channel touches a region in exactly one
place, `gate_hot_enrichment`, and there it may only REFUSE. That asymmetry is a
rule: no gate result may be used to choose, tune or rank a region, and no region
parameter may be moved to make a gate pass.

TARGET is the axial trunk band: the specimen mask, minus the yolk, minus the
thick anterior tissue, restricted to the deep central band. It is NOT the
notochord and must never be called one. It necessarily contains floor plate and
neural tube, and floor plate is the model's worst predicted off-target on all six
designs at 0.368 to 0.503 of target activity. Pooling target with worst off-target
biases L DOWN. This is the reason L is a lower bound, and it is not fixable by
better segmentation in a single widefield plane.

OFF-TARGET is the rest of the axial trunk, outside the band and outside a guard
ring. Two candidates are refused:

  - THE YOLK. Easiest to segment, worst possible denominator, and the positive
    control refutes it from the data in hand. Background-subtracted FP means from
    the earlier run's primary rows: yolk 1415.0 / 1635.4 / 680.1 against
    body-excluding-yolk 970.4 / 1110.6 / 296.8. The yolk is the brightest
    compartment in every view INCLUDING the known notochord driver, so
    band-over-yolk reads 0.775, 0.488 and 0.269 and scores a working notochord
    driver as notochord-depleted. At 48 to 53 hpf the yolk is an acellular mass
    with no notochord transcription; its signal is autofluorescence plus
    out-of-focus haze. The oracle's 25 celltype labels also contain no yolk
    label, so a band-over-yolk ratio would divide a prediction by a region the
    model never scored. The yolk's only role here is exclusion from both regions.
  - THE HEAD, as the primary denominator. Nine of the 25 labels sit anterior to
    the otic vesicle and none is a notochord target, so the head is a real
    off-target, but it is a different optical situation: different depth,
    different thickness, different out-of-focus load, and it is separated from
    the band by the whole embryo rather than by a few micrometres. Adjacent
    tissue keeps the optics matched, which is the only reason the ratio divides
    out illumination. The head is computed and reported as a pre-registered
    secondary denominator, never as the primary.

THE AUTOMATIC BAND IS RETIRED
=============================
`CORE_FRACTION = 0.55` is refused and must not be re-tuned. Its own validity gate
rejected two of three views: on randomseed/Pos0 the band held 5.0% of the
brightest 0.5% of in-embryo FP pixels, an enrichment of 0.827x, DEPLETED of the
signal it claimed to localise; on tbxta/Pos1 it held 0.069%, enrichment 0.027x,
depleted 37-fold. It disagreed with itself across two views of one embryo,
covering 42.7% of non-yolk tissue on Pos0 and 8.0% on Pos1. The recorded failure
is anatomical, not parametric: on tbxta/Pos1, 92.6% of the band sat within 10
downsampled px of the yolk boundary, so the band was tracing the yolk rim. Moving
`--core-fraction` to make that gate pass is the exact move the gate exists to
forbid.

A publishable target region must therefore be HAND-DRAWN on brightfield with the
fluorescence channel hidden, by two people who know zebrafish anatomy, and
recorded with `--mask-provenance human --reviewed-by <name>`. The automatic band
survives here only as the centre of the sensitivity sweep, and every value
derived from it is written to a separate file with `publishable=False` on every
row.

Outputs
-------
`specificity.csv`         one row per series: L (empty when refused), both region
                          areas, the background estimate, every refusal reason,
                          and the permitted-comparisons field.
`region_sensitivity.csv`  provisional L against each swept region parameter.
                          Evidence for the refusal, never a result.

Usage
-----
    python 08_specificity.py --selftest
    python 08_specificity.py --out-dir <dir>
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import logging
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage as ndi
from skimage.filters import gaussian, threshold_otsu
from skimage.measure import label, regionprops
from skimage.morphology import remove_small_objects, skeletonize


def _load_module(path: Path, name: str) -> Any:
    """Import a sibling script by file location.

    `import _io` cannot reach `_io.py`: `_io` is the CPython builtin behind the
    stdlib `io`, and builtin modules outrank every sys.path entry, so the import
    silently returns the stdlib module. Scripts whose names start with a digit
    cannot be imported at all. Loading by location solves both.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_HERE = Path(__file__).resolve().parent
_io = _load_module(_HERE / "_io.py", "specificity_io")
_ingest = _load_module(_HERE / "_ingest.py", "specificity_ingest")
_quant = _load_module(_HERE / "06_quantify.py", "specificity_quant")

logger = logging.getLogger("wetlab_validation.specificity")

DEFAULT_BASE = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
DEFAULT_LIF = DEFAULT_BASE / "raw_lif/2026-08-10_thunder/20260810_agenticCRE_noto_V2.lif"

# --------------------------------------------------------------------------
# Predictions. Read off the design table, recorded here so the report can put
# the prediction beside the refusal without a second lookup.
#
# `t` is carried ONLY to show what is NOT being tested. Nothing in this module
# joins `t` to an image.
# --------------------------------------------------------------------------

PREDICTIONS = {
    "randomseed":      {"design": "ISM_random_seed_42",     "log_gap": 1.725, "t": 1.119},
    "noto16c02":       {"design": "ISM_NOTO16_C02_noto_v2", "log_gap": 1.716, "t": 1.058},
    "noto16c03foxa2":  {"design": "ISM_NOTO16_C03_foxa2",   "log_gap": 1.559, "t": 1.031},
    "tbxta":           {"design": "tbxta positive control",  "log_gap": None, "t": None},
    "hst3tbxta":       {"design": "Hs_T3_tbxta control",     "log_gap": None, "t": None},
}

# Series-name hint to construct slug. Asserted against curation.csv at run time,
# so a hint that has drifted from the curated table refuses instead of guessing.
HINT_TO_SLUG = {
    "tbxta": "tbxta",
    "hs_t3": "hst3tbxta",
    "c02": "noto16c02",
    "c03": "noto16c03foxa2",
    "random": "randomseed",
}

# The two designs that can never be separated by any assay, at any n.
UNRESOLVABLE_PAIR = ("randomseed", "noto16c02")
UNRESOLVABLE_DELTA = abs(PREDICTIONS["randomseed"]["log_gap"]
                         - PREDICTIONS["noto16c02"]["log_gap"])

# The largest predicted contrast the panel offers. Any tolerance looser than this
# describes a metric that cannot resolve even the easiest comparison available.
LARGEST_PANEL_CONTRAST = abs(PREDICTIONS["randomseed"]["log_gap"]
                             - PREDICTIONS["noto16c03foxa2"]["log_gap"])

# --------------------------------------------------------------------------
# Pre-registered parameters. Every one is a stated choice, not a measurement.
# None may be moved to make a gate pass.
# --------------------------------------------------------------------------

# The scale every morphological constant in `06_quantify` was set at:
# 0.7310 um/px on the Micro-Manager frames, downsampled by 4.
REFERENCE_DS_PIXEL_UM = 0.7310 * 4

BAND_CORE_FRACTION = 0.55       # centre of the sweep, NOT a publishable region
YOLK_CORE_FRACTION = 0.90       # matches 06_quantify
TRUNK_THICK_FACTOR = 1.6        # above this multiple of the typical half-thickness: head
# Excluded from both regions, so the point spread function cannot carry band
# signal into the pixels that make up the denominator.
GUARD_RING_DS = 2
HALO_MARGIN_DS = 15             # specimen dilation before the background patch

SWEEP_CORE_FRACTIONS = (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70)
SWEEP_YOLK_FRACTIONS = (0.85, 0.90, 0.95)
SWEEP_GUARD_RINGS = (0, 1, 2, 4)
SWEEP_DOWNSAMPLE_DELTAS = (-1, 0, 1)

# Stability and agreement tolerances, both set to the largest predicted contrast
# on the panel. A metric whose value moves further than that under a change of
# region parameter, or between two drawers, cannot resolve the easiest question
# it is being asked. Derived from the predictions, never from the images.
STABILITY_TOLERANCE_LOG = LARGEST_PANEL_CONTRAST
DRAWER_TOLERANCE_LOG = LARGEST_PANEL_CONTRAST

TRIM_FRACTION = 0.001           # top 0.1% of region pixels, for the debris check
TRIM_TOLERANCE_LOG = 0.05

SIGNAL_K_SIGMA = 5.0            # a region mean must clear K * pixel noise
HOT_PERCENTILE = 0.5
HOT_FRACTION_FLOOR = 0.20
HOT_ENRICHMENT_FLOOR = 1.0
YOLK_RIM_MARGIN_DS = 10
YOLK_RIM_SHARE_LIMIT = 0.35
AREA_SHARE_LIMIT = 0.50         # above this the band is most of the axial trunk
MIN_BAND_WIDTH_DS = 3.0         # a band thinner than this is not a region
SATURATION_LEVEL = 64535
MAX_SATURATED_FRACTION = 1e-4
SECTION_LIMIT_MULTIPLE = 1.0

# Emission wavelength used for the widefield optical section, lambda / NA^2.
# 0.51 um is the value the earlier analysis used; the Leica channel metadata
# records 525 nm, which moves the section by 3%.
EMISSION_UM = 0.51

# Two views of one embryo. Measured in the earlier stage and carried here so the
# permitted-comparisons field can bar treating them as n=2.
NON_INDEPENDENT_VIEWS = _quant.NON_INDEPENDENT_VIEWS

PASS = "PASS"
FAIL = "FAIL"
NOT_EVALUATED = "NOT_EVALUATED"


# --------------------------------------------------------------------------
# Scale
# --------------------------------------------------------------------------


def downsample_step(pixel_size_um: float | None, delta: int = 0) -> int:
    """Choose the striding step that holds the downsampled pixel near the reference.

    Every morphological constant reused from `06_quantify` -- the 20-px sealing
    disk, the 9-px texture window, the 15-px background halo, the 10-px yolk-rim
    margin -- is expressed in DOWNSAMPLED PIXELS and was set on frames at 0.7310
    um/px with a fixed step of 4, that is 2.924 um per downsampled pixel. The
    Leica series span 0.62 to 3.41 um/px, a factor of 5.5. Holding the step at 4
    would make the sealing disk 272 um across on the coarsest series, half an
    embryo, and every constant would mean something different on every series.

    Choosing the step so the downsampled pixel stays near the reference keeps all
    of those constants at a fixed PHYSICAL size. `delta` shifts the step by one so
    the sweep can show what the choice costs.
    """
    if pixel_size_um is None or not np.isfinite(pixel_size_um) or pixel_size_um <= 0:
        return max(1, 4 + delta)
    step = int(round(REFERENCE_DS_PIXEL_UM / float(pixel_size_um)))
    return max(1, step + delta)


def optical_section_um(numerical_aperture: float | None) -> float:
    """Widefield axial resolution, lambda / NA^2.

    This is the depth a single widefield plane integrates. It is not a
    segmentation parameter and nothing downstream tunes on it; it decides whether
    a target band in one plane is optically distinct from the tissue behind it.
    """
    if (numerical_aperture is None or not np.isfinite(numerical_aperture)
            or numerical_aperture <= 0):
        return float("nan")
    return EMISSION_UM / (float(numerical_aperture) ** 2)


# --------------------------------------------------------------------------
# Regions, from brightfield only
#
# REGION CONSTRUCTION BEGINS. Everything between this marker and the matching
# one below is scanned by `test_regions_cannot_see_the_fluorescence_channel`,
# which tokenises the block and refuses any identifier naming the fluorescence
# channel. A region must not be reachable from the channel being measured.
# --------------------------------------------------------------------------


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Binary dilation by a Euclidean disk, through the distance transform.

    Identical to `scipy.ndimage.binary_dilation(mask, structure=disk(radius))`
    with the default border value: `skimage.morphology.disk(r)` is exactly the set
    of integer offsets within Euclidean distance r, so a pixel is in the dilation
    exactly when its distance to the nearest True pixel is at most r. Padding with
    False reproduces the same border behaviour.

    This is not a shortcut. The naive form costs one pass per structuring-element
    pixel, and `yolk_region` dilates by a disk of radius ~107 on these frames,
    which is 36000 element pixels over 313000 image pixels. Measured on one
    Micro-Manager field: 1.07 s against 0.02 s, and `test_fast_morphology_matches_scipy`
    asserts bit equality rather than assuming it.
    """
    if radius <= 0:
        return mask.copy()
    padded = np.pad(mask, radius, constant_values=False)
    grown = ndi.distance_transform_edt(~padded) <= radius
    return grown[radius:-radius, radius:-radius]


def _erode(mask: np.ndarray, radius: int) -> np.ndarray:
    """Binary erosion by a Euclidean disk. Border pixels erode, matching scipy."""
    if radius <= 0:
        return mask.copy()
    padded = np.pad(mask, radius, constant_values=False)
    kept = ndi.distance_transform_edt(padded) > radius
    return kept[radius:-radius, radius:-radius]


def _close(mask: np.ndarray, radius: int) -> np.ndarray:
    """Binary closing by a Euclidean disk: dilate, then erode."""
    return _erode(_dilate(mask, radius), radius)


def _specimen_mask(bf_ds: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """The specimen mask, sealing the yolk interior that intensity alone loses.

    Step for step the algorithm of `06_quantify.embryo_region`, with the two disk
    closings routed through `_close`. `test_fast_morphology_matches_scipy` asserts
    the two agree bit for bit, so this is the same mask, faster.

    Why the sealing step exists, from that function's own record: on
    tbxta/embryo3/Pos0 the intensity threshold loses the yolk interior, because
    that yolk images as bright granular tissue sitting near the field median. The
    mask then covered 11.3% of the frame against 23.4% on its sibling view.
    Leaving the yolk outside the specimen would put it inside the background patch,
    and the yolk autofluoresces, so the background level every measurement here
    subtracts would carry yolk signal.
    """
    notes: list[str] = []
    base, base_notes = _quant.segment_embryo(bf_ds)
    notes.extend(base_notes)
    base_fraction = float(base.mean())

    seal = int(_quant.SEAL_RADIUS)
    envelope = ndi.binary_fill_holes(_close(base, seal))
    texture = gaussian(_quant.local_std(bf_ds.astype(np.float64), _quant.TEXTURE_WINDOW), sigma=2)
    textured = texture > threshold_otsu(texture)

    mask = base | (envelope & textured)
    mask = ndi.binary_fill_holes(_close(mask, seal))

    labels = label(mask)
    if labels.max() == 0:
        raise ValueError("no specimen found")
    components = sorted(regionprops(labels), key=lambda p: -p.area)
    mask = ndi.binary_fill_holes(labels == components[0].label)

    gained = float(mask.mean()) - base_fraction
    if gained > 0.005:
        notes.append(f"the sealing step added {gained:.1%} of the frame to the intensity mask "
                     f"({base_fraction:.1%} -> {mask.mean():.1%})")
    if len(components) > 1 and components[1].area > 0.2 * components[0].area:
        notes.append(f"second object is {components[1].area / components[0].area:.0%} of the "
                     "specimen area; debris or a second specimen may have been picked")
    return mask, notes


def _yolk_mask(specimen: np.ndarray, fraction: float) -> tuple[np.ndarray, dict[str, Any], list[str]]:
    """The yolk as the thick, round core of the specimen, grown back out.

    Step for step the algorithm of `06_quantify.yolk_region`, with the erosion
    depth exposed as an argument so the sweep can move it, and with the large
    dilation routed through `_dilate`. Bit equality with that function at its own
    0.90 is asserted in the self-test.

    The dilation uses the SAME depth the erosion used. Dilating by the full
    inscribed radius instead makes the region a disk of about 1.1r and then hole
    filling seals the pocket between that disk and the trunk, which over-grew the
    yolk to 64% and 76% of the specimen on two fields of view and cut the trunk in
    two.
    """
    notes: list[str] = []
    distance = ndi.distance_transform_edt(specimen)
    seed = np.unravel_index(int(np.argmax(distance)), distance.shape)
    radius = float(distance[seed])

    depth = max(1, int(round(fraction * radius)))
    core_labels = label(distance >= fraction * radius)
    core = core_labels == core_labels[seed]
    mask = ndi.binary_fill_holes(_dilate(core, depth) & specimen)

    prop = max(regionprops(label(mask)), key=lambda p: p.area)
    circularity = float(4 * np.pi * prop.area / (prop.perimeter ** 2)) if prop.perimeter else 0.0
    area_fraction = float(mask.sum() / max(specimen.sum(), 1))

    info = {"centre_yx": (int(seed[0]), int(seed[1])), "inscribed_radius_ds": radius,
            "erosion_fraction": float(fraction), "area_ds": int(mask.sum()),
            "area_fraction_of_specimen": area_fraction, "circularity": circularity}
    if circularity < _quant.YOLK_MIN_CIRCULARITY:
        notes.append(f"yolk circularity {circularity:.2f} below {_quant.YOLK_MIN_CIRCULARITY}; the "
                     "region has probably leaked along the trunk")
    if area_fraction > _quant.YOLK_MAX_AREA_FRACTION:
        notes.append(f"yolk covers {area_fraction:.0%} of the specimen, above "
                     f"{_quant.YOLK_MAX_AREA_FRACTION:.0%}")
    return mask, info, notes


def build_anatomy(bf_ds: np.ndarray, yolk_fraction: float = YOLK_CORE_FRACTION) -> dict[str, Any]:
    """The expensive half: specimen, yolk, trunk, head, axial trunk, background.

    Split from the cheap half so the sensitivity sweep can vary the band depth and
    the guard ring without repeating this. That is not only faster, it isolates the
    parameter: two settings that share an anatomy differ in nothing else.
    """
    notes: list[str] = []
    specimen, specimen_notes = _specimen_mask(bf_ds)
    notes.extend(specimen_notes)

    yolk, yolk_info, yolk_notes = _yolk_mask(specimen, yolk_fraction)
    notes.extend(yolk_notes)

    trunk = remove_small_objects(specimen & ~yolk, 200)
    if not trunk.any():
        raise ValueError("no tissue left after removing the yolk")

    _, half_thickness, relative_depth = _quant.local_thickness(trunk)
    skeleton = skeletonize(trunk)
    on_skeleton = half_thickness[skeleton] if skeleton.any() else half_thickness[trunk]
    typical = float(np.median(on_skeleton)) if on_skeleton.size else 0.0

    # The head holds no notochord and is the thickest tissue once the yolk is gone,
    # so it is capped by local thickness rather than trimmed along an axis: an
    # arclength trim needs the anterior-posterior call, which the orientation
    # sidecar grades LOW on two of the three Micro-Manager fields.
    head = trunk & (half_thickness > TRUNK_THICK_FACTOR * typical)
    axial = trunk & ~head
    if not axial.any():
        raise ValueError("the thickness cap classified the whole trunk as head")

    background = ~_dilate(specimen, HALO_MARGIN_DS)
    near_yolk = _dilate(yolk, YOLK_RIM_MARGIN_DS) & ~yolk

    return {
        "specimen": specimen, "yolk": yolk, "trunk": trunk, "head": head,
        "axial": axial, "background": background, "near_yolk": near_yolk,
        "relative_depth": relative_depth,
        "info": {
            "yolk_fraction": yolk_fraction,
            "specimen_area_fraction_of_frame": float(specimen.mean()),
            "yolk": yolk_info,
            "trunk_area_ds": int(trunk.sum()),
            "head_area_ds": int(head.sum()),
            "axial_area_ds": int(axial.sum()),
            "head_share_of_trunk": float(head.sum() / max(trunk.sum(), 1)),
            "background_area_fraction_of_frame": float(background.mean()),
            "half_thickness_median_ds": typical,
            "notes": notes,
        },
    }


def derive_regions(anatomy: dict[str, Any], core_fraction: float = BAND_CORE_FRACTION,
                   guard_ring_ds: int = GUARD_RING_DS) -> dict[str, Any]:
    """The cheap half: the target band, the guard ring, and the off-target region.

    TARGET is the deep central band of the axial trunk. It is NOT the notochord.
    Placing the notochord at its anatomical position needs the dorsoventral axis,
    and on curled specimens in one projection that axis is not resolvable from
    brightfield: two attempts were made in the earlier stage and both put the
    region on yolk periderm. So the side call is abandoned rather than guessed,
    and the band -- which needs no axis, no ordering and no side -- is used
    instead. It contains floor plate and neural tube, and floor plate is the
    model's worst predicted off-target at 0.368 to 0.503 of target activity, so
    pooling them biases the ratio DOWN. That is why L is a lower bound.

    OFF-TARGET is the remaining axial trunk, outside a guard ring. Without the
    ring the point spread function and the out-of-focus haze carry band signal
    into the pixels immediately beside the band, which are the denominator, and
    the ratio is then partly a ratio of the band against itself.
    """
    axial = anatomy["axial"]
    band = axial & (anatomy["relative_depth"] >= core_fraction)
    band = _close(band, 2) & axial
    band = remove_small_objects(band, 40, connectivity=2)
    if not band.any():
        raise ValueError(f"the target band came back empty at core_fraction {core_fraction}")

    guard = (_dilate(band, guard_ring_ds) & ~band) if guard_ring_ds > 0 else np.zeros_like(band)
    off_target = axial & ~band & ~guard
    if not off_target.any():
        raise ValueError(f"the off-target region came back empty at core_fraction {core_fraction}")

    band_depth = ndi.distance_transform_edt(band)
    info = dict(anatomy["info"])
    info.update({
        "core_fraction": core_fraction,
        "guard_ring_ds": guard_ring_ds,
        "band_area_ds": int(band.sum()),
        "off_target_area_ds": int(off_target.sum()),
        "guard_area_ds": int(guard.sum()),
        "band_share_of_axial": float(band.sum() / max(axial.sum(), 1)),
        "band_share_hugging_yolk_rim": float((band & anatomy["near_yolk"]).sum()
                                             / max(band.sum(), 1)),
        "band_width_ds": 2.0 * float(np.median(band_depth[band])),
        "band_components": int(ndi.label(band)[1]),
    })
    return {
        "specimen": anatomy["specimen"], "yolk": anatomy["yolk"], "trunk": anatomy["trunk"],
        "head": anatomy["head"], "axial": axial, "band": band, "guard": guard,
        "off_target": off_target, "background": anatomy["background"],
        "relative_depth": anatomy["relative_depth"], "info": info,
    }


def build_regions(bf_ds: np.ndarray, core_fraction: float = BAND_CORE_FRACTION,
                  yolk_fraction: float = YOLK_CORE_FRACTION,
                  guard_ring_ds: int = GUARD_RING_DS) -> dict[str, Any]:
    """Both halves, for callers that measure one setting."""
    return derive_regions(build_anatomy(bf_ds, yolk_fraction), core_fraction, guard_ring_ds)


# --------------------------------------------------------------------------
# REGION CONSTRUCTION ENDS.
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# Background field and the estimator
# --------------------------------------------------------------------------


def background_field(fp: np.ndarray, background: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Fit the tilted background plane and report the pixel noise beside it.

    A scalar background cannot remove a gradient, and on the Micro-Manager frames
    the off-specimen median moves about 1400 counts across frame quadrants while
    the band-to-off-target difference on the positive control is about 170. A
    scalar leaves a residual that depends on where in the frame a region sits,
    which is exactly the confound a within-embryo ratio exists to remove.

    `06_quantify.fit_background_plane` and `06_quantify.noise_sigma` are reused
    unchanged. `noise_sigma` differences neighbouring background pixels, which
    cancels the gradient; a spread of background VALUES measures the gradient and
    returned about 750 counts on this batch where the pixel noise is far smaller.
    """
    surface, plane_info = _quant.fit_background_plane(fp, background)
    stats = _quant.background_stats(fp, background)
    return surface, {**plane_info, **{f"background_{k}": v for k, v in stats.items()}}


def region_signal(
    fp: np.ndarray, surface: np.ndarray, mask: np.ndarray, trim_fraction: float = 0.0
) -> dict[str, float]:
    """Background-subtracted region statistics.

    The mean of `fp - surface` over the mask equals the mean of `fp` minus the
    mean of `surface`, so this is `F - Bhat(x)` with Bhat evaluated at the
    region's own position. Both halves are reported so the reader can see the
    background the subtraction removed rather than take the difference on trust.

    `trim_fraction` drops the brightest pixels of the region. It exists for the
    debris check and is never used for the published value.
    """
    if not mask.any():
        return {"mean": float("nan"), "mean_raw": float("nan"), "background": float("nan"),
                "q50": float("nan"), "q90": float("nan"), "n_pixels": 0}
    corrected = (fp - surface)[mask]
    if trim_fraction > 0 and corrected.size > 10:
        keep = corrected <= np.quantile(corrected, 1.0 - trim_fraction)
        corrected = corrected[keep]
    return {
        "mean": float(corrected.mean()),
        "mean_raw": float(fp[mask].mean()),
        "background": float(surface[mask].mean()),
        "q50": float(np.quantile(corrected, 0.50)),
        "q90": float(np.quantile(corrected, 0.90)),
        "n_pixels": int(corrected.size),
    }


def sham_region_spread(field: np.ndarray, mask: np.ndarray, background: np.ndarray,
                       stride: int = 16, min_placements: int = 8,
                       max_placements: int = 400,
                       allow_component_fallback: bool = True) -> dict[str, Any]:
    """How far a region-sized mean wanders when there is nothing under it.

    This replaces a stated noise floor with a measured one, and the difference is
    not cosmetic. The obvious floor -- five times the per-PIXEL noise -- is the
    detection threshold for one pixel, not for a mean over 80000 of them. On
    randomseed/embryo1/Pos0 the per-pixel noise is 197.0 counts, so that floor
    would be 985 counts, while the naive standard error of the mean is 197.0 /
    sqrt(82240) = 0.7 counts. The two differ by a factor of 1400 and neither is
    right: the pixels are spatially correlated by out-of-focus haze, residual
    gradient and debris, so the true spread lies between them and no assumed
    correlation length can be trusted to say where.

    So it is measured. The region mask -- its exact shape, not a rectangle of the
    same area, because a thin ribbon and a blob average a correlated field
    differently -- is slid across the off-specimen patch on a fixed grid. At every
    offset where it lands entirely on background, the mean of the
    background-subtracted field under it is recorded. The robust spread of those
    values IS the uncertainty on `F - Bhat` for a region of this size and shape,
    with the real correlation structure included and nothing assumed.

    Offsets are tested by direct indexing rather than by transform. A transform
    evaluates every offset at once, which is elegant and cost the process its
    memory on a 2048 x 2448 frame with a 1000 x 1500 region. A fixed grid capped at
    `max_placements` bounds both time and memory, and it is deterministic: no
    random offsets, so two runs give the same number.
    """
    area = int(mask.sum())
    if area == 0 or not background.any():
        return {"evaluated": False, "reason": "empty region or empty background patch"}

    rows = np.nonzero(mask.any(axis=1))[0]
    cols = np.nonzero(mask.any(axis=0))[0]
    top, left = int(rows[0]), int(cols[0])
    height = int(rows[-1]) - top + 1
    width = int(cols[-1]) - left + 1
    if height > field.shape[0] or width > field.shape[1]:
        return {"evaluated": False, "reason": "the region's bounding box is larger than the frame"}

    ys, xs = np.nonzero(mask)
    ys = (ys - top).astype(np.int32)
    xs = (xs - left).astype(np.int32)
    shape_used = "whole region"
    # A coarse subsample prunes most offsets in a fraction of the work; only the
    # survivors pay for a full test of every mask pixel.
    probe = max(1, area // 512)
    probe_ys, probe_xs = ys[::probe], xs[::probe]

    values: list[float] = []
    for offset_y in range(0, field.shape[0] - height + 1, stride):
        for offset_x in range(0, field.shape[1] - width + 1, stride):
            if not background[probe_ys + offset_y, probe_xs + offset_x].all():
                continue
            if not background[ys + offset_y, xs + offset_x].all():
                continue
            values.append(float(field[ys + offset_y, xs + offset_x].mean()))
            if len(values) >= max_placements:
                break
        if len(values) >= max_placements:
            break

    if len(values) < min_placements and allow_component_fallback:
        # A region wrapped around a curled specimen has a bounding box nearly as
        # large as the frame, and then no placement fits. Its largest connected
        # component is a genuine sub-shape of the same region and does fit. A
        # smaller region averages less, so the spread it returns is LARGER than the
        # whole region's: the fallback can only make the floor stricter, never
        # looser. That direction is stated because it costs something -- an
        # over-strict floor refuses rows it need not -- and the reader has to be
        # able to see which rows it applied to.
        labels, count = ndi.label(mask)
        if count > 1:
            sizes = ndi.sum(mask, labels, index=np.arange(1, count + 1))
            largest = mask & (labels == int(np.argmax(sizes)) + 1)
            inner = sham_region_spread(field, largest, background, stride=stride,
                                       min_placements=min_placements,
                                       max_placements=max_placements,
                                       allow_component_fallback=False)
            if inner.get("evaluated"):
                inner["shape_used"] = (f"largest of {count} components, "
                                       f"{int(largest.sum())} of {area} px")
                inner["whole_region_area_px"] = area
                inner["floor_is_conservative"] = True
                return inner

    if len(values) < min_placements:
        return {"evaluated": False, "n_placements": len(values),
                "reason": f"only {len(values)} sham placement(s) of a {area}-px region fit entirely "
                          f"inside the off-specimen patch; {min_placements} are required"}
    array = np.asarray(values, dtype=np.float64)
    return {"evaluated": True, "n_placements": int(array.size), "region_area_px": area,
            "shape_used": shape_used, "floor_is_conservative": False,
            "sham_mean": float(np.median(array)),
            "sham_sigma": float(_quant.robust_sigma(array)),
            "sham_min": float(array.min()), "sham_max": float(array.max())}


def log_ratio(numerator: float, denominator: float) -> float:
    """ln(numerator / denominator), or NaN when the log is undefined.

    A non-positive background-subtracted mean is not a small number, it is a
    region at or below the background level. Returning NaN rather than clipping
    keeps that case visible to the gate instead of turning it into a large
    negative L.
    """
    if not (np.isfinite(numerator) and np.isfinite(denominator)):
        return float("nan")
    if numerator <= 0 or denominator <= 0:
        return float("nan")
    return float(math.log(numerator / denominator))


def specificity(
    fp: np.ndarray, regions: dict[str, Any], step: int, shape: tuple[int, int]
) -> dict[str, Any]:
    """Compute L and every quantity the gates need, at full resolution.

    Segmentation happens downsampled; measurement happens on the full frame with
    the masks expanded by pixel replication, so no fluorescence pixel is averaged
    away before it is measured.
    """
    full = {name: _quant.upsample_mask(regions[name], step, shape)
            for name in ("band", "off_target", "head", "yolk", "background",
                         "specimen", "axial", "guard")}
    surface, background_info = background_field(fp, full["background"])
    noise = float(background_info.get("background_noise_sigma", float("nan")))

    target = region_signal(fp, surface, full["band"])
    off = region_signal(fp, surface, full["off_target"])
    head = region_signal(fp, surface, full["head"])
    yolk = region_signal(fp, surface, full["yolk"])
    target_trim = region_signal(fp, surface, full["band"], TRIM_FRACTION)
    off_trim = region_signal(fp, surface, full["off_target"], TRIM_FRACTION)

    residual = fp - surface
    sham_target = sham_region_spread(residual, full["band"], full["background"])
    sham_off = sham_region_spread(residual, full["off_target"], full["background"])

    # How many independent samples a region mean is actually worth.
    #
    # For a mean of N independent pixels each with spread s, the standard error is
    # s / sqrt(N). The sham scan measures that standard error directly, so
    # N_eff = (s / SE_measured)^2. When N_eff comes back near 1 the region mean
    # carries the uncertainty of a SINGLE measurement however many pixels it holds,
    # because the field varies on the scale of the region rather than the pixel.
    # That is a statement about the acquisition, not about the enhancer.
    naive_se = (noise / math.sqrt(target["n_pixels"])
                if np.isfinite(noise) and target["n_pixels"] > 0 else float("nan"))
    if sham_target.get("evaluated") and sham_target["sham_sigma"] > 0 and np.isfinite(noise):
        effective_n = (noise / sham_target["sham_sigma"]) ** 2
    else:
        effective_n = float("nan")

    out = {
        "masks_full": full,
        "surface": surface,
        "sham_target": sham_target,
        "sham_off_target": sham_off,
        "naive_standard_error": naive_se,
        "effective_independent_samples": effective_n,
        "background_info": background_info,
        "noise_sigma": noise,
        "target": target,
        "off_target": off,
        "head": head,
        "yolk": yolk,
        "L": log_ratio(target["mean"], off["mean"]),
        "L_q90": log_ratio(target["q90"], off["q50"]),
        "L_trimmed": log_ratio(target_trim["mean"], off_trim["mean"]),
        "L_head_denominator": log_ratio(target["mean"], head["mean"]),
        "L_yolk_denominator_refused": log_ratio(target["mean"], yolk["mean"]),
    }
    return out


# --------------------------------------------------------------------------
# Gates
#
# Every gate is a pure function of already-measured quantities. Each returns
# PASS, FAIL or NOT_EVALUATED, and a FAIL withholds L rather than printing it
# with a warning beside it: a number that is definitionally wrong must not reach
# a CSV column someone later plots.
#
# NOT_EVALUATED is a distinct outcome on purpose. A gate whose input the
# instrument never recorded has not passed, and reporting it as PASS would be a
# check that cannot fail.
# --------------------------------------------------------------------------


def _gate(name: str, status: str, reason: str = "", **detail: Any) -> dict[str, Any]:
    return {"gate": name, "status": status, "reason": reason, "detail": detail}


def gate_mask_provenance(provenance: str | None, reviewed_by: str | None) -> dict[str, Any]:
    """The target region must be hand-drawn on brightfield and signed for.

    The automatic band is retired, so this gate fires on every series until a
    person draws the region. That is the intended behaviour and not a placeholder.
    """
    if provenance == "human" and reviewed_by:
        return _gate("mask_provenance", PASS, provenance=provenance, reviewed_by=reviewed_by)
    if provenance == "human":
        return _gate("mask_provenance", FAIL,
                     "provenance claims a human drew the region but names nobody; nothing may "
                     "claim a person was involved without naming them")
    return _gate(
        "mask_provenance", FAIL,
        f"target region provenance is {provenance!r}, not a signed hand drawing. The automatic "
        f"band at core_fraction {BAND_CORE_FRACTION} is retired: its own validity gate rejected "
        "two of three views of this batch (enrichment 0.827x and 0.027x, both DEPLETED of the "
        "signal the band claimed to localise) and it disagreed with itself across two views of one "
        "embryo (42.7% against 8.0% of non-yolk tissue). L is withheld",
        provenance=provenance)


def gate_two_drawers(n_drawers: int) -> dict[str, Any]:
    """Two independent drawings are required, so the mask's own spread is measurable.

    One drawing gives a number with no error bar on the step that dominates the
    error. Two give the between-drawer spread, which feeds `gate_drawer_agreement`.
    """
    if n_drawers >= 2:
        return _gate("two_drawers", PASS, n_drawers=n_drawers)
    return _gate("two_drawers", FAIL,
                 f"{n_drawers} independent drawing(s) of the target region; two are required so "
                 "the mask's contribution to the spread in L can be measured rather than assumed",
                 n_drawers=n_drawers)


def gate_drawer_agreement(l_values: list[float]) -> dict[str, Any]:
    """Two drawers must land within the largest contrast the panel asks L to resolve."""
    finite = [v for v in l_values if np.isfinite(v)]
    if len(finite) < 2:
        return _gate("drawer_agreement", NOT_EVALUATED,
                     "fewer than two finite per-drawer values of L", n_values=len(finite))
    spread = float(max(finite) - min(finite))
    if spread <= DRAWER_TOLERANCE_LOG:
        return _gate("drawer_agreement", PASS, spread_log=spread,
                     tolerance_log=DRAWER_TOLERANCE_LOG)
    return _gate("drawer_agreement", FAIL,
                 f"two drawings of the same specimen give L values {spread:.3f} log units apart, "
                 f"above the {DRAWER_TOLERANCE_LOG:.3f} tolerance. The mask disagreement is larger "
                 "than the largest contrast on the panel, so the mask decides the answer",
                 spread_log=spread, tolerance_log=DRAWER_TOLERANCE_LOG, values=finite)


def gate_region_stability(sweep: list[dict[str, Any]]) -> dict[str, Any]:
    """L must not move further under a change of region parameter than the contrast it must resolve.

    The tolerance is the largest predicted contrast on this panel, 1.725 - 1.559 =
    0.166 log units. A metric whose value swings further than that when the region
    definition moves cannot answer even the easiest question asked of it, and the
    region parameter -- not the biology -- is then setting the answer.
    """
    values = [row["L"] for row in sweep if np.isfinite(row.get("L", float("nan")))]
    if len(values) < 2:
        return _gate("region_stability", NOT_EVALUATED,
                     "no region-parameter sweep to evaluate. A hand-drawn mask has no core_fraction "
                     "to vary, so `drawer_agreement` carries this load instead -- and it cannot be "
                     "skipped, because `two_drawers` FAILS whenever fewer than two drawings exist",
                     n_values=len(values))
    swing = float(max(values) - min(values))
    if swing <= STABILITY_TOLERANCE_LOG:
        return _gate("region_stability", PASS, swing_log=swing,
                     tolerance_log=STABILITY_TOLERANCE_LOG, n_settings=len(values))
    worst = max(sweep, key=lambda r: r["L"] if np.isfinite(r.get("L", float("nan"))) else -np.inf)
    best = min(sweep, key=lambda r: r["L"] if np.isfinite(r.get("L", float("nan"))) else np.inf)
    return _gate("region_stability", FAIL,
                 f"L swings {swing:.3f} log units across the region-parameter sweep "
                 f"({best['parameter']}={best['value']} gives {best['L']:.3f}, "
                 f"{worst['parameter']}={worst['value']} gives {worst['L']:.3f}), above the "
                 f"{STABILITY_TOLERANCE_LOG:.3f} tolerance. That swing is "
                 f"{swing / STABILITY_TOLERANCE_LOG:.1f}x the largest predicted contrast on the "
                 f"panel and {swing / UNRESOLVABLE_DELTA:.0f}x the predicted gap between the two "
                 "tied designs, so the region definition sets the answer",
                 swing_log=swing, tolerance_log=STABILITY_TOLERANCE_LOG, n_settings=len(values))


def gate_hot_enrichment(fp: np.ndarray, masks: dict[str, np.ndarray]) -> dict[str, Any]:
    """The target region must contain the fluorescence it claims to localise.

    THIS READS THE FLUORESCENCE CHANNEL, AND IT IS THE ONLY PLACE THAT DOES. It is
    not circular because it runs one way: it can only FALSIFY a brightfield-derived
    region. A region that claims to localise the signal must contain it, so failing
    proves the region wrong. Passing proves nothing, which is what the
    area-normalised criterion is for -- a region covering half the specimen holds
    half the bright pixels by chance.

    The asymmetry is a rule. This result must never be used to choose, tune or rank
    a region, and no region parameter may be moved to make it pass.
    """
    band = masks["band"]
    specimen = masks["specimen"]
    if not band.any() or not specimen.any():
        return _gate("hot_enrichment", NOT_EVALUATED, "no target region or no specimen mask")
    cutoff = float(np.percentile(fp[specimen], 100.0 - HOT_PERCENTILE))
    hot = specimen & (fp >= cutoff)
    n_hot = int(hot.sum())
    if n_hot == 0:
        return _gate("hot_enrichment", NOT_EVALUATED, "no pixels above the brightness cutoff")
    area_share = float(band.sum() / specimen.sum())
    hot_fraction = float((hot & band).sum() / n_hot)
    enrichment = hot_fraction / area_share if area_share > 0 else float("nan")
    detail = {"hot_fraction": hot_fraction, "area_share": area_share,
              "enrichment": enrichment, "n_hot": n_hot}
    reasons = []
    if hot_fraction < HOT_FRACTION_FLOOR:
        reasons.append(
            f"only {hot_fraction:.1%} of the brightest {HOT_PERCENTILE}% of in-specimen "
            f"fluorescence pixels fall inside the target region, below the "
            f"{HOT_FRACTION_FLOOR:.0%} floor")
    if np.isfinite(enrichment) and enrichment < HOT_ENRICHMENT_FLOOR:
        reasons.append(
            f"the region covers {area_share:.1%} of the specimen but holds {hot_fraction:.1%} of "
            f"the bright pixels, an enrichment of {enrichment:.3f}x: it is DEPLETED of the signal "
            f"it claims to localise")
    if reasons:
        return _gate("hot_enrichment", FAIL, "; ".join(reasons), **detail)
    return _gate("hot_enrichment", PASS, **detail)


def gate_specimen_mask(info: dict[str, Any]) -> dict[str, Any]:
    """The specimen mask must plausibly be a specimen, not the background.

    The reused segmenter carries a FRAME-SIZE-DEPENDENT constant: it fills any
    enclosed region below 200000 downsampled pixels. On the Micro-Manager frames
    the downsampled background is about 240000 px and survives. On a Leica series
    whose pixel size forces a coarser step the downsampled frame can be smaller
    than that, the background is then filled as though it were a hole, and the
    mask returns the whole frame. That is a real failure of the reused segmenter
    at a frame size it was never set for, and it refuses here rather than being
    silently measured.
    """
    fraction = float(info["specimen_area_fraction_of_frame"])
    if 0.02 <= fraction <= 0.60:
        return _gate("specimen_mask", PASS, area_fraction=fraction)
    if fraction > 0.60:
        return _gate("specimen_mask", FAIL,
                     f"the specimen mask covers {fraction:.0%} of the frame. The threshold has "
                     "caught the background, most likely because the downsampled frame is smaller "
                     "than the segmenter's 200000-px hole-filling constant, so the background was "
                     "filled as a hole",
                     area_fraction=fraction)
    return _gate("specimen_mask", FAIL,
                 f"the specimen mask covers {fraction:.1%} of the frame, below 2%. Either the "
                 "specimen is out of frame or the threshold found only debris",
                 area_fraction=fraction)


def gate_head_cap(info: dict[str, Any]) -> dict[str, Any]:
    """The thickness cap that removes the head must not remove most of the trunk.

    The cap drops tissue thicker than 1.6 times the typical half-thickness. On a
    curled specimen imaged in one projection, the trunk folds over itself and the
    folded part reads as thick, so the cap removes trunk rather than head. Measured
    on randomseed/embryo1/Pos0: 27708 of 36884 downsampled px of non-yolk tissue,
    75%, were classed head. What remains is not the axial trunk.
    """
    share = float(info["head_share_of_trunk"])
    if share <= 0.50:
        return _gate("head_cap", PASS, share=share)
    return _gate("head_cap", FAIL,
                 f"the thickness cap classed {share:.0%} of the non-yolk tissue as head, above the "
                 "50% limit. On a curled specimen the folded trunk reads as thick, so the cap is "
                 "removing trunk; what is left is not the axial trunk",
                 share=share)


def gate_yolk_rim(info: dict[str, Any]) -> dict[str, Any]:
    """The band must not be tracing the ring of yolk left between the fitted disc and the outline."""
    share = float(info["band_share_hugging_yolk_rim"])
    if share <= YOLK_RIM_SHARE_LIMIT:
        return _gate("yolk_rim", PASS, share=share, limit=YOLK_RIM_SHARE_LIMIT)
    return _gate("yolk_rim", FAIL,
                 f"{share:.0%} of the target band lies within {YOLK_RIM_MARGIN_DS} downsampled px "
                 f"of the yolk boundary, above the {YOLK_RIM_SHARE_LIMIT:.0%} limit. The band is "
                 "following the yolk rim, not the axial trunk",
                 share=share, limit=YOLK_RIM_SHARE_LIMIT)


def gate_band_area_share(info: dict[str, Any]) -> dict[str, Any]:
    """A band that is most of the axial trunk drives L to zero by construction."""
    share = float(info["band_share_of_axial"])
    if share <= AREA_SHARE_LIMIT:
        return _gate("band_area_share", PASS, share=share, limit=AREA_SHARE_LIMIT)
    return _gate("band_area_share", FAIL,
                 f"the target band covers {share:.0%} of the axial trunk, above the "
                 f"{AREA_SHARE_LIMIT:.0%} limit. Target and off-target then share most of their "
                 "tissue and L is near zero by construction, whatever the enhancer does",
                 share=share, limit=AREA_SHARE_LIMIT)


def gate_band_width(info: dict[str, Any], ds_pixel_um: float) -> dict[str, Any]:
    """The band must be thick enough, in downsampled pixels, to be a region.

    A notochord is 40 to 55 um across. Below a few downsampled pixels the closing
    and small-object steps that build the band dominate its shape, so the band is
    an artefact of the morphology rather than a sample of the tissue.
    """
    width_ds = float(info["band_width_ds"])
    width_um = width_ds * ds_pixel_um if np.isfinite(ds_pixel_um) else float("nan")
    if width_ds >= MIN_BAND_WIDTH_DS:
        return _gate("band_width", PASS, width_ds=width_ds, width_um=width_um,
                     minimum_ds=MIN_BAND_WIDTH_DS)
    return _gate("band_width", FAIL,
                 f"the target band is {width_ds:.1f} downsampled px wide ({width_um:.1f} um), "
                 f"below the {MIN_BAND_WIDTH_DS} px minimum. At that width the morphological "
                 "closing sets the band's shape, not the tissue",
                 width_ds=width_ds, width_um=width_um, minimum_ds=MIN_BAND_WIDTH_DS)


def gate_region_signal(target: dict[str, float], off: dict[str, float],
                       sham_target: dict[str, Any], sham_off: dict[str, Any],
                       noise: float) -> dict[str, Any]:
    """Both region means must be positive and must clear the measured sham spread.

    A non-positive background-subtracted mean makes the log undefined: the region
    sits at or below the background level, which is a fact about the data and not a
    small number to be clipped.

    The floor is `SIGNAL_K_SIGMA` times the spread of the SAME region shape placed
    on empty background, from `sham_region_spread`. That is the uncertainty on
    `F - Bhat` for a region of this size, measured with the field's real
    correlation structure rather than assumed from a per-pixel noise figure. The
    per-pixel noise is reported alongside for context and is not the floor.
    """
    failures: list[str] = []
    detail: dict[str, Any] = {"target_mean": target["mean"], "off_target_mean": off["mean"],
                              "pixel_noise_sigma": noise}
    unevaluated: list[str] = []

    for side, stats, sham in (("target", target, sham_target),
                              ("off_target", off, sham_off)):
        value = stats["mean"]
        if not np.isfinite(value):
            failures.append(f"{side} mean is not finite")
            continue
        if value <= 0:
            failures.append(
                f"{side} background-subtracted mean is {value:+.1f} counts, at or below the "
                "background level, so the log is undefined")
            continue
        if not sham.get("evaluated"):
            unevaluated.append(f"{side}: {sham.get('reason', 'sham spread not measured')}")
            continue
        floor = SIGNAL_K_SIGMA * sham["sham_sigma"]
        detail[f"{side}_sham_sigma"] = sham["sham_sigma"]
        detail[f"{side}_floor"] = floor
        detail[f"{side}_n_placements"] = sham["n_placements"]
        if value < floor:
            failures.append(
                f"{side} background-subtracted mean is {value:.1f} counts against a "
                f"{SIGNAL_K_SIGMA:.0f}-sigma floor of {floor:.1f}, measured from "
                f"{sham['n_placements']} sham placements of the same region shape on empty "
                f"background (spread {sham['sham_sigma']:.1f} counts)")

    if failures:
        return _gate("region_signal", FAIL, "; ".join(failures), **detail)
    if unevaluated:
        return _gate("region_signal", NOT_EVALUATED, "; ".join(unevaluated), **detail)
    return _gate("region_signal", PASS, **detail)


def gate_debris_trim(l_value: float, l_trimmed: float) -> dict[str, Any]:
    """The mean must not depend on the brightest 0.1% of region pixels.

    A single bright particle -- the 69x70 px object in the c03-1 and c03-2 field is
    4830 pixels -- moves a mean and does not move a Q90. Comparing the untrimmed
    mean with the trimmed one measures whether such an object is setting L.
    """
    if not (np.isfinite(l_value) and np.isfinite(l_trimmed)):
        return _gate("debris_trim", NOT_EVALUATED, "L or its trimmed variant is not finite",
                     L=l_value, L_trimmed=l_trimmed)
    delta = abs(l_value - l_trimmed)
    if delta <= TRIM_TOLERANCE_LOG:
        return _gate("debris_trim", PASS, delta_log=delta, tolerance_log=TRIM_TOLERANCE_LOG)
    return _gate("debris_trim", FAIL,
                 f"removing the top {TRIM_FRACTION:.1%} of region pixels moves L by {delta:.3f} "
                 f"log units, above the {TRIM_TOLERANCE_LOG} tolerance. A handful of pixels, most "
                 "likely debris, is setting the value",
                 delta_log=delta, tolerance_log=TRIM_TOLERANCE_LOG)


def gate_quantile_sign(l_value: float, l_q90: float) -> dict[str, Any]:
    """The primary and the pre-registered secondary must agree on the sign.

    They estimate different things -- the mean cancels clonal dose, Q90 is biased
    upward by it -- so their magnitudes are allowed to differ. A sign disagreement
    means the two disagree about whether the target is enriched at all, and both
    are then refused.
    """
    if not (np.isfinite(l_value) and np.isfinite(l_q90)):
        return _gate("quantile_sign", NOT_EVALUATED, "L or L_q90 is not finite",
                     L=l_value, L_q90=l_q90)
    if (l_value >= 0) == (l_q90 >= 0):
        return _gate("quantile_sign", PASS, L=l_value, L_q90=l_q90)
    return _gate("quantile_sign", FAIL,
                 f"L is {l_value:+.3f} and the pre-registered secondary L_q90 is {l_q90:+.3f}; "
                 "the two disagree about whether the target region is enriched at all",
                 L=l_value, L_q90=l_q90)


def gate_background_gradient(background_info: dict[str, Any], target: dict[str, float],
                             off: dict[str, float]) -> dict[str, Any]:
    """The background gradient across the specimen must be smaller than the effect.

    The background plane is extrapolated under the specimen. If that extrapolation
    covers more counts than the target-minus-off-target difference, then where in
    the frame a region happens to sit changes L by more than the biology does.
    """
    span = float(background_info.get("span_across_embryo", float("nan")))
    effect = abs(float(target["mean"]) - float(off["mean"]))
    if not (np.isfinite(span) and np.isfinite(effect)):
        return _gate("background_gradient", NOT_EVALUATED,
                     "background span or region difference is not finite",
                     span=span, effect=effect)
    if span < effect:
        return _gate("background_gradient", PASS, span=span, effect=effect,
                     ratio=span / effect if effect else float("inf"))
    return _gate("background_gradient", FAIL,
                 f"the fitted background plane spans {span:.1f} counts across the specimen while "
                 f"the target-minus-off-target difference is {effect:.1f} counts, a ratio of "
                 f"{span / effect if effect else float('inf'):.1f}x. Where in the frame a region "
                 "sits moves L more than the enhancer does",
                 span=span, effect=effect,
                 ratio=span / effect if effect else float("inf"))


def gate_saturation(fp: np.ndarray, specimen: np.ndarray) -> dict[str, Any]:
    """A clipped numerator cannot be divided by anything.

    Saturated pixels record a ceiling, not a value, so the target mean is a lower
    bound of unknown size and the ratio is not a ratio of two measurements.
    """
    if not specimen.any():
        return _gate("saturation", NOT_EVALUATED, "no specimen mask")
    fraction = float((fp[specimen] >= SATURATION_LEVEL).mean())
    if fraction <= MAX_SATURATED_FRACTION:
        return _gate("saturation", PASS, fraction=fraction, limit=MAX_SATURATED_FRACTION)
    return _gate("saturation", FAIL,
                 f"{fraction:.2%} of in-specimen fluorescence pixels sit at or above "
                 f"{SATURATION_LEVEL} counts, above the {MAX_SATURATED_FRACTION:.2%} limit. Those "
                 "pixels record the container ceiling, not a value",
                 fraction=fraction, limit=MAX_SATURATED_FRACTION)


def gate_optical_section(section_um: float, band_width_um: float) -> dict[str, Any]:
    """In a single widefield plane, the section must be thinner than the band is wide.

    A 40 to 55 um notochord is sampled laterally by every series in this batch:
    15 to 21 px at the c03 series' 2.604 to 2.671 um/px, 13 px at the random
    series' 3.409 um/px, 70 to 72 px at the tbxta series' 0.624 to 0.639 um/px.
    Lateral sampling is not the obstacle, and any claim that it is should be
    corrected.

    The obstacle is axial. lambda / NA^2 at 0.51 um gives 43.0 um at NA 0.1089 and
    10.3 um at NA 0.2229, in ONE plane through a roughly 600 um embryo. When the
    section is thicker than the band is wide, a target pixel integrates more
    out-of-band tissue along the optical axis than in-band tissue across it, so
    the target region contains its own denominator.
    """
    if not (np.isfinite(section_um) and np.isfinite(band_width_um)) or band_width_um <= 0:
        return _gate("optical_section", NOT_EVALUATED,
                     "numerical aperture or band width not available; the instrument did not "
                     "record an objective for this series",
                     section_um=section_um, band_width_um=band_width_um)
    if section_um <= SECTION_LIMIT_MULTIPLE * band_width_um:
        return _gate("optical_section", PASS, section_um=section_um,
                     band_width_um=band_width_um)
    return _gate("optical_section", FAIL,
                 f"the widefield optical section is {section_um:.1f} um while the target band is "
                 f"{band_width_um:.1f} um wide, a ratio of {section_um / band_width_um:.1f}x. In a "
                 "single plane the target region integrates more out-of-band tissue along the "
                 "optical axis than in-band tissue across it",
                 section_um=section_um, band_width_um=band_width_um,
                 ratio=section_um / band_width_um)


ALL_GATE_NAMES = (
    "mask_provenance", "two_drawers", "drawer_agreement", "region_stability",
    "hot_enrichment", "specimen_mask", "head_cap", "yolk_rim", "band_area_share",
    "band_width", "region_signal", "debris_trim", "quantile_sign",
    "background_gradient", "saturation", "optical_section",
)


# --------------------------------------------------------------------------
# Region-parameter sensitivity
# --------------------------------------------------------------------------


def sweep_regions(
    bf: np.ndarray, fp: np.ndarray, pixel_size_um: float | None
) -> list[dict[str, Any]]:
    """Recompute L across each region parameter, one at a time.

    This is the evidence for the refusal, not a result. Every row it produces is
    written with `publishable=False`, because every row uses the retired automatic
    band. What it answers is narrow and decisive: does the number move more when
    the region definition moves than it moves between the constructs being
    compared?

    Four parameters, each varied while the others hold: the band depth, the yolk
    erosion depth (the yolk feeds the trunk, so yolk instability is region
    instability), the guard ring, and the downsampling step. The anatomy is cached
    per (yolk fraction, step), so a change of band depth or guard ring is isolated
    to that change and repeats none of the expensive segmentation.
    """
    rows: list[dict[str, Any]] = []
    baseline_step = downsample_step(pixel_size_um)
    cache: dict[tuple[int, float], Any] = {}

    def anatomy_for(step: int, yolk_fraction: float) -> Any:
        key = (step, yolk_fraction)
        if key not in cache:
            cache[key] = build_anatomy(_quant.downsample(bf, step), yolk_fraction)
        return cache[key]

    plan: list[tuple[str, Any, int, float, float, int]] = []
    for value in SWEEP_CORE_FRACTIONS:
        plan.append(("core_fraction", value, baseline_step, YOLK_CORE_FRACTION,
                     value, GUARD_RING_DS))
    for value in SWEEP_YOLK_FRACTIONS:
        plan.append(("yolk_fraction", value, baseline_step, value,
                     BAND_CORE_FRACTION, GUARD_RING_DS))
    for value in SWEEP_GUARD_RINGS:
        plan.append(("guard_ring_ds", value, baseline_step, YOLK_CORE_FRACTION,
                     BAND_CORE_FRACTION, value))
    for delta in SWEEP_DOWNSAMPLE_DELTAS:
        step = downsample_step(pixel_size_um, delta)
        plan.append(("downsample_step", step, step, YOLK_CORE_FRACTION,
                     BAND_CORE_FRACTION, GUARD_RING_DS))

    for parameter, value, step, yolk_fraction, core_fraction, guard in plan:
        row = {"parameter": parameter, "value": value, "downsample_step": step,
               "L": float("nan"), "target_mean": float("nan"),
               "off_target_mean": float("nan"), "band_area_ds": 0,
               "off_target_area_ds": 0, "error": ""}
        try:
            regions = derive_regions(anatomy_for(step, yolk_fraction), core_fraction, guard)
            measured = specificity(fp, regions, step, fp.shape)
            row.update({
                "L": measured["L"],
                "target_mean": measured["target"]["mean"],
                "off_target_mean": measured["off_target"]["mean"],
                "band_area_ds": regions["info"]["band_area_ds"],
                "off_target_area_ds": regions["info"]["off_target_area_ds"],
            })
        except Exception as error:  # a failed setting is a data point, not a crash
            row["error"] = f"{type(error).__name__}: {error}"
        rows.append(row)
    return rows


def determinism_check(bf: np.ndarray, pixel_size_um: float | None) -> dict[str, Any]:
    """Build the regions twice from identical input and compare bit for bit.

    The earlier attempt recorded a yolk region that came back different sizes on
    one specimen. Two explanations fit that: the segmentation is not
    deterministic, or the two runs saw different views. They call for opposite
    fixes, so this separates them instead of assuming one.
    """
    step = downsample_step(pixel_size_um)
    bf_ds = _quant.downsample(bf, step)
    first = build_regions(bf_ds)
    second = build_regions(bf_ds)
    identical = {name: bool(np.array_equal(first[name], second[name]))
                 for name in ("specimen", "yolk", "band", "off_target")}
    return {
        "deterministic": all(identical.values()),
        "per_mask": identical,
        "yolk_inscribed_radius_ds": first["info"]["yolk"]["inscribed_radius_ds"],
        "yolk_area_ds": first["info"]["yolk"]["area_ds"],
    }


# --------------------------------------------------------------------------
# Optics classes and permitted comparisons
# --------------------------------------------------------------------------


def optics_class(record: dict[str, Any]) -> str:
    """A token two series share only when their optics and exposure match exactly.

    L divides out exposure and gain, so those are not why the class is narrow.
    Resolution is. The dilution of the target band by the tissue beside it depends
    on how well the two are separated: at 3.409 um/px the band is 13 px across and
    heavily mixed with its surroundings, at 0.624 um/px it is 70 px and better
    separated. Different mixing means a different compression of L, and L is a
    lower bound whose tightness therefore changes with resolution. Two series at
    different resolution are measuring the same quantity with different amounts of
    the bias that makes it a lower bound.
    """
    def token(prefix: str, value: Any, digits: int) -> str:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return f"{prefix}?"
        if not np.isfinite(number):
            return f"{prefix}?"
        return f"{prefix}{number:.{digits}f}"

    return "|".join((
        str(record["instrument"]),
        token("px", record.get("pixel_size_um"), 2),
        token("na", record.get("numerical_aperture"), 3),
        token("exp", record.get("fp_exposure_ms"), 0),
    ))


def permitted_comparisons(record: dict[str, Any], class_members: dict[str, set[str]],
                          refused: bool) -> tuple[str, str]:
    """What this row may and may not be compared against.

    Returned as two `;`-separated token lists so a reader cannot take a number out
    of the table without also taking the constraint on it.
    """
    permitted: list[str] = []
    barred: list[str] = []

    if refused:
        permitted.append("NONE:value_withheld")
    else:
        permitted.append("within_construct_across_independent_specimens")

    key = record["optics_class"]
    constructs = class_members.get(key, set())
    others = sorted(constructs - {record["construct_slug"]})
    if others and not refused:
        permitted.append("across_constructs_same_optics_class:" + ",".join(others))
    else:
        barred.append(f"across_constructs:no_second_construct_in_optics_class[{key}]")

    barred.append("across_instruments:different_projection_depth_and_optical_section")
    barred.append("across_optics_classes:resolution_changes_the_band_dilution_bias")

    group = record.get("view_group")
    if group:
        barred.append(f"views_of_one_embryo_as_n2[{group}]")

    if record["construct_slug"] in UNRESOLVABLE_PAIR:
        other = [s for s in UNRESOLVABLE_PAIR if s != record["construct_slug"]][0]
        barred.append(
            f"{PREDICTIONS[record['construct_slug']]['design']}"
            f"_vs_{PREDICTIONS[other]['design']}"
            f":predicted_delta_log_gap_{UNRESOLVABLE_DELTA:.3f}_unresolvable_at_any_n")

    return ";".join(permitted), ";".join(barred)


# --------------------------------------------------------------------------
# Readers
# --------------------------------------------------------------------------


def micromanager_records(base: Path) -> list[dict[str, Any]]:
    """One record per Micro-Manager field of view, from `_io.discover_fovs`."""
    raw_root = base / "raw"
    records: list[dict[str, Any]] = []
    if not raw_root.is_dir():
        logger.warning("no Micro-Manager raw tree at %s", raw_root)
        return records
    for found in _io.discover_fovs(raw_root):
        key = f"{found['arm']}/{found['embryo']}/{found['position']}"
        group_name, group = _quant.view_group(key)
        probe = _io.probe_ome_tiff(found["path"])
        meta = _io.parse_mm_metadata(found["metadata_path"]) if found.get("metadata_path") else {}
        names = probe.get("channel_names") or meta.get("channel_names") or []
        roles = _io.classify_channels(list(names))
        exposures = meta.get("exposure_ms_per_channel") or {}
        fp_name = names[roles["gfp_index"]] if names and roles.get("gfp_index") is not None else None
        records.append({
            "instrument": "micromanager",
            "series": key,
            "path": Path(found["path"]),
            "metadata_path": found.get("metadata_path"),
            "construct_slug": HINT_TO_SLUG.get(found["arm"].lower(), found["arm"].lower()),
            "bf_index": roles.get("bf_index", 0),
            "fp_index": roles.get("gfp_index", 1),
            # The Micro-Manager metadata's 0.14 um/px is stale: it is 143x smaller
            # than the 20 um z step. The value used here is the one the earlier
            # stage inferred from stage travel against image shift, 561.4 um over
            # 768 px, and it carries that inference.
            "pixel_size_um": _quant.PIXEL_SIZE_UM,
            "pixel_size_source": "inferred from stage travel (561.4 um) over image shift (768 px)",
            "numerical_aperture": None,
            "fp_exposure_ms": _first_float(exposures, fp_name),
            "view_group": group_name,
            "shared_rows_px": (group or {}).get("shared_rows_px"),
            "n_planes": None,
        })
    return records


def _first_float(mapping: dict[str, Any], key: str | None) -> float | None:
    if key is None:
        return None
    value = mapping.get(key)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def leica_records(lif_path: Path) -> tuple[list[dict[str, Any]], Any]:
    """One record per Leica series, plus the open `readlif` handle.

    `probe_lif` reads magnification, pixel size, numerical aperture and exposure
    from the file's own metadata. Nothing here guesses an objective from a series
    name: the names carry 4x, 6.3x and 8x while the metadata reports 3.296x, 6.514x
    and 8.188x for the same series, and the numerical aperture varies independently
    of magnification (0.139 against 0.194 at about 8.1x).
    """
    lif_file_cls = _ingest._load_readlif()
    handle = lif_file_cls(str(lif_path))
    probe = _ingest.probe_lif(lif_path)
    images = list(handle.get_iter_image())
    if len(images) != len(probe["series"]):
        raise AssertionError(
            f"{len(probe['series'])} series in the metadata but {len(images)} readable images. "
            "Metadata is attached by position, so a mismatch would give a series another "
            "series' acquisition settings.")

    records: list[dict[str, Any]] = []
    for index, series in enumerate(probe["series"]):
        if int(series.get("n_z") or 1) != 1:
            raise AssertionError(
                f"series {series['name']} has {series['n_z']} z planes; this module measures "
                "single planes only and has no projection machinery")
        roles = series["channel_roles"]
        hint = _ingest.parse_series_name(series["name"])["construct_hint"]
        slug = HINT_TO_SLUG.get((hint or "").lower())
        fp_channel = [c for c in series["channels"] if c["index"] == roles["fp_index"]][0]
        records.append({
            "instrument": "leica_thunder",
            "series": series["name"],
            "series_index": index,
            "image": images[index],
            "construct_slug": slug,
            "construct_hint": hint,
            "bf_index": roles["bf_index"],
            "fp_index": roles["fp_index"],
            "channel_roles_confident": bool(roles.get("confident")),
            "pixel_size_um": series.get("pixel_size_um"),
            "pixel_size_source": "leica metadata",
            "numerical_aperture": series.get("numerical_aperture"),
            "magnification": series.get("magnification"),
            "fp_exposure_ms": fp_channel.get("exposure_ms"),
            "view_group": None,
            "shared_rows_px": None,
            "n_planes": 1,
        })
    return records, handle


def read_micromanager_planes(record: dict[str, Any], matched_planes: int
                             ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Mean projection over the matched plane set, for both channels.

    The plane count is matched across fields of view so the axial SPAN is equal.
    It does not equalise absolute depth: the two tbxta positions were acquired
    over different z ranges, so their projections are different depth slabs of one
    specimen.
    """
    bf = _quant.read_projections(record["path"], record["bf_index"], matched_planes)
    fp = _quant.read_projections(record["path"], record["fp_index"], matched_planes)
    z_by_plane = _quant.plane_z_positions(record.get("metadata_path"))
    axial = _quant.z_range(z_by_plane, range(fp["matched_planes"]))
    info = {"n_planes_in_file": fp["n_planes"], "planes_used": fp["matched_planes"], **axial}
    return bf[("matched11", "mean")], fp[("matched11", "mean")], info


def read_leica_planes(record: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """The single optical plane of both channels. Nothing is projected."""
    def plane(channel: int) -> np.ndarray:
        frame = np.asarray(record["image"].get_frame(z=0, t=0, c=int(channel), m=0))
        if frame.ndim != 2:
            raise AssertionError(f"{record['series']}: got a {frame.ndim}-dimensional frame")
        return frame.astype(np.float32)
    bf = plane(record["bf_index"])
    fp = plane(record["fp_index"])
    return bf, fp, {"n_planes_in_file": 1, "planes_used": 1,
                    "z_min_um": float("nan"), "z_max_um": float("nan"),
                    "z_span_um": float("nan")}


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

SPECIFICITY_COLUMNS = [
    "instrument", "series", "construct_slug", "design", "predicted_log_gap",
    "L", "L_q90", "L_head_denominator",
    "target_mean_minus_background", "off_target_mean_minus_background",
    "background_at_target", "background_at_off_target",
    "background_median", "background_noise_sigma", "background_span_across_specimen",
    "target_sham_sigma", "off_target_sham_sigma", "sham_placements", "signal_floor",
    "sham_shape_used", "naive_standard_error", "effective_independent_samples",
    "target_area_px", "off_target_area_px", "guard_area_px", "head_area_px",
    "yolk_area_px", "background_area_px",
    "target_area_um2", "off_target_area_um2",
    "pixel_size_um", "pixel_size_source", "downsample_step", "ds_pixel_size_um",
    "numerical_aperture", "optical_section_um", "band_width_um",
    "fp_exposure_ms", "n_planes_in_file", "planes_used", "z_span_um",
    "optics_class", "mask_provenance", "n_drawers",
    "region_stability_swing_log", "region_stability_tolerance_log",
    "value_status", "n_gates_failed", "refusal_reasons", "gate_status",
    "permitted_comparisons", "barred_comparisons", "notes",
]

SENSITIVITY_COLUMNS = [
    "instrument", "series", "construct_slug", "parameter", "value",
    "downsample_step", "provisional_L", "target_mean", "off_target_mean",
    "band_area_ds", "off_target_area_ds", "publishable", "why_not_publishable",
    "error",
]

NOT_PUBLISHABLE = (
    "every row uses the RETIRED automatic band at a swept core_fraction; the band's own validity "
    "gate rejected two of three views of this batch. These values exist to measure how far L moves "
    "when the region definition moves, and for no other purpose"
)


def refuse_raw_tree(out_dir: Path) -> None:
    """Refuse to write anywhere inside the read-only acquisition trees."""
    resolved = out_dir.resolve()
    for name in ("raw", "raw_lif"):
        forbidden = (DEFAULT_BASE / name).resolve()
        if resolved == forbidden or forbidden in resolved.parents:
            raise SystemExit(
                f"refusing to write to {resolved}: it is inside the read-only acquisition tree "
                f"{forbidden}")


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> Path:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _cell(row.get(key)) for key in columns})
    return path


def _cell(value: Any) -> Any:
    """Render one cell. A withheld value is EMPTY, never a number and never a zero."""
    if value is None:
        return ""
    if isinstance(value, float):
        if not np.isfinite(value):
            return ""
        return f"{value:.6g}"
    if isinstance(value, (list, tuple)):
        return " | ".join(str(item) for item in value)
    return value


# --------------------------------------------------------------------------
# One series, end to end
# --------------------------------------------------------------------------


def measure_series(record: dict[str, Any], bf: np.ndarray, fp: np.ndarray,
                   plane_info: dict[str, Any], provenance: str | None,
                   reviewed_by: str | None, drawer_values: list[float],
                   run_sweep: bool = True) -> dict[str, Any]:
    """Measure one series, run every gate, and decide whether L may be published.

    The order matters. Regions are built from brightfield; L is computed; then the
    gates run. No gate result feeds back into a region.
    """
    step = downsample_step(record.get("pixel_size_um"))
    pixel = record.get("pixel_size_um")
    ds_pixel = (float(pixel) * step) if pixel and np.isfinite(float(pixel)) else float("nan")

    row: dict[str, Any] = {
        "instrument": record["instrument"],
        "series": record["series"],
        "construct_slug": record.get("construct_slug") or "",
        "design": (PREDICTIONS.get(record.get("construct_slug") or "") or {}).get("design", ""),
        "predicted_log_gap": (PREDICTIONS.get(record.get("construct_slug") or "")
                              or {}).get("log_gap"),
        "pixel_size_um": pixel,
        "pixel_size_source": record.get("pixel_size_source", ""),
        "downsample_step": step,
        "ds_pixel_size_um": ds_pixel,
        "numerical_aperture": record.get("numerical_aperture"),
        "fp_exposure_ms": record.get("fp_exposure_ms"),
        "n_planes_in_file": plane_info.get("n_planes_in_file"),
        "planes_used": plane_info.get("planes_used"),
        "z_span_um": plane_info.get("z_span_um"),
        "optics_class": record["optics_class"],
        "mask_provenance": provenance or "auto",
        "n_drawers": len(drawer_values),
    }
    gates: list[dict[str, Any]] = []
    notes: list[str] = []

    try:
        bf_ds = _quant.downsample(bf, step)
        regions = build_regions(bf_ds)
        info = regions["info"]
        measured = specificity(fp, regions, step, fp.shape)
    except Exception as error:
        row["value_status"] = "REFUSED"
        row["refusal_reasons"] = [f"segmentation failed: {type(error).__name__}: {error}"]
        row["n_gates_failed"] = 1
        row["gate_status"] = "segmentation=FAIL"
        row["notes"] = notes
        row["_sweep"] = []
        return row

    notes.extend(info["notes"])
    section = optical_section_um(record.get("numerical_aperture"))
    band_width_um = info["band_width_ds"] * ds_pixel if np.isfinite(ds_pixel) else float("nan")

    sweep = sweep_regions(bf, fp, pixel) if run_sweep else []

    gates.append(gate_mask_provenance(provenance, reviewed_by))
    gates.append(gate_two_drawers(len(drawer_values)))
    gates.append(gate_drawer_agreement(drawer_values))
    gates.append(gate_region_stability(sweep))
    gates.append(gate_hot_enrichment(fp, measured["masks_full"]))
    gates.append(gate_specimen_mask(info))
    gates.append(gate_head_cap(info))
    gates.append(gate_yolk_rim(info))
    gates.append(gate_band_area_share(info))
    gates.append(gate_band_width(info, ds_pixel))
    gates.append(gate_region_signal(measured["target"], measured["off_target"],
                                    measured["sham_target"], measured["sham_off_target"],
                                    measured["noise_sigma"]))
    gates.append(gate_debris_trim(measured["L"], measured["L_trimmed"]))
    gates.append(gate_quantile_sign(measured["L"], measured["L_q90"]))
    gates.append(gate_background_gradient(measured["background_info"],
                                          measured["target"], measured["off_target"]))
    gates.append(gate_saturation(fp, measured["masks_full"]["specimen"]))
    gates.append(gate_optical_section(section, band_width_um))

    missing = set(ALL_GATE_NAMES) - {g["gate"] for g in gates}
    if missing:
        raise AssertionError(f"gates defined but never run: {sorted(missing)}")

    failed = [g for g in gates if g["status"] == FAIL]
    publishable = not failed

    stability = next(g for g in gates if g["gate"] == "region_stability")

    row.update({
        "L": measured["L"] if publishable else None,
        "L_q90": measured["L_q90"] if publishable else None,
        "L_head_denominator": measured["L_head_denominator"] if publishable else None,
        "target_mean_minus_background": measured["target"]["mean"],
        "off_target_mean_minus_background": measured["off_target"]["mean"],
        "background_at_target": measured["target"]["background"],
        "background_at_off_target": measured["off_target"]["background"],
        "background_median": measured["background_info"].get("background_median"),
        "background_noise_sigma": measured["noise_sigma"],
        "background_span_across_specimen": measured["background_info"].get("span_across_embryo"),
        "target_sham_sigma": measured["sham_target"].get("sham_sigma"),
        "off_target_sham_sigma": measured["sham_off_target"].get("sham_sigma"),
        "sham_placements": measured["sham_target"].get("n_placements"),
        "signal_floor": (SIGNAL_K_SIGMA * measured["sham_target"]["sham_sigma"]
                         if measured["sham_target"].get("evaluated") else None),
        "sham_shape_used": measured["sham_target"].get("shape_used", ""),
        "naive_standard_error": measured["naive_standard_error"],
        "effective_independent_samples": measured["effective_independent_samples"],
        "target_area_px": measured["target"]["n_pixels"],
        "off_target_area_px": measured["off_target"]["n_pixels"],
        "guard_area_px": int(measured["masks_full"]["guard"].sum()),
        "head_area_px": measured["head"]["n_pixels"],
        "yolk_area_px": measured["yolk"]["n_pixels"],
        "background_area_px": int(measured["masks_full"]["background"].sum()),
        "target_area_um2": (measured["target"]["n_pixels"] * float(pixel) ** 2
                            if pixel and np.isfinite(float(pixel)) else None),
        "off_target_area_um2": (measured["off_target"]["n_pixels"] * float(pixel) ** 2
                               if pixel and np.isfinite(float(pixel)) else None),
        "optical_section_um": section,
        "band_width_um": band_width_um,
        "region_stability_swing_log": stability["detail"].get("swing_log"),
        "region_stability_tolerance_log": STABILITY_TOLERANCE_LOG,
        "value_status": "MEASURED" if publishable else "REFUSED",
        "n_gates_failed": len(failed),
        "refusal_reasons": [f"{g['gate']}: {g['reason']}" for g in failed],
        "gate_status": [f"{g['gate']}={g['status']}" for g in gates],
        "notes": notes,
        "_gates": gates,
        "_sweep": sweep,
        "_measured": measured,
        "_info": info,
    })
    return row


# --------------------------------------------------------------------------
# Self-test
#
# Every gate is shown FAILING on a mutated input and PASSING on the honest one.
# A gate that only ever passes is not a check, and a metric that only ever
# refuses might be refusing because it is broken rather than because the data is
# thin. Both directions are therefore demonstrated, and the synthetic specimen
# runs the whole path end to end and emits a number.
# --------------------------------------------------------------------------

SYNTHETIC_PIXEL_UM = 0.7310
SYNTHETIC_NA = 0.30


def synthetic_specimen(seed: int = 20260819) -> dict[str, Any]:
    """A specimen with a known answer, built from geometry rather than from an image.

    Brightfield: a bright field with a dark elongated bar (the trunk), a thicker
    bulge at one end (the head), and a large granular disc (the yolk). Tissue reads
    darker than the field, as it does on both instruments: the real frames measure
    8323 to 10193 counts in tissue against 13342 to 16480 in the background, and
    these values sit inside that.

    Fluorescence: a tilted background, then a bright central strip of the bar, a
    dimmer remainder, and a dim yolk. The strip is the central 45% of the bar's
    thickness, which is what `relative_depth >= 0.55` selects, so the built-in
    answer is ln(800/200) = 1.386 up to boundary mixing.

    The fluorescence channel is built from the GEOMETRY, not from the segmenter's
    output, so the measurement is not compared against its own mask.

    The frame is 2048 x 2448, the real Micro-Manager size. That is not cosmetic.
    The reused segmenter fills any enclosed region below 200000 downsampled pixels,
    so on a smaller frame the background is filled as a hole and the mask returns
    the whole frame -- which is what `gate_specimen_mask` exists to catch. A
    fixture below that size would test the gate instead of the metric.
    """
    rng = np.random.default_rng(seed)
    height, width = 2048, 2448
    rows = np.arange(height)[:, None]
    cols = np.arange(width)[None, :]

    bar_centre, bar_half = 520, 96
    bar = (np.abs(rows - bar_centre) <= bar_half) & (cols >= 300) & (cols < 2000)
    # A round head at the far end, thick enough for the thickness cap to reach it,
    # and thinner than the yolk so the yolk still wins the distance transform.
    bulge = ((rows - bar_centre) ** 2 + (cols - 1980) ** 2) <= 210 ** 2
    yolk = ((rows - 900) ** 2 + (cols - 700) ** 2) <= 320 ** 2
    tissue = bar | bulge | yolk

    bf = np.full((height, width), 15000.0, dtype=np.float32)
    bf[bar | bulge] = 9000.0
    bf[yolk] = 11000.0
    bf += rng.normal(0.0, 80.0, bf.shape).astype(np.float32)
    bf[yolk] += rng.normal(0.0, 250.0, int(yolk.sum())).astype(np.float32)

    true_band = bar & (np.abs(rows - bar_centre) <= int(0.45 * bar_half))
    fp = (300.0 + 0.03 * rows + 0.02 * cols).astype(np.float32)
    fp = fp + 800.0 * true_band + 200.0 * ((bar | bulge) & ~true_band) + 100.0 * yolk
    fp = fp + rng.normal(0.0, 6.0, fp.shape).astype(np.float32)

    return {"bf": bf, "fp": fp.astype(np.float32), "true_band": true_band,
            "tissue": tissue, "true_L": math.log(800.0 / 200.0)}


def _synthetic_record(**overrides: Any) -> dict[str, Any]:
    record = {
        "instrument": "synthetic", "series": "fixture", "construct_slug": "randomseed",
        "pixel_size_um": SYNTHETIC_PIXEL_UM, "pixel_size_source": "synthetic fixture",
        "numerical_aperture": SYNTHETIC_NA, "fp_exposure_ms": 500.0,
        "view_group": None, "shared_rows_px": None, "n_planes": 1,
    }
    record.update(overrides)
    record["optics_class"] = optics_class(record)
    return record


def _expect(failures: list[str], label: str, gate: dict[str, Any], wanted: str) -> None:
    """Record a failure when a gate does not land on the wanted status."""
    got = gate["status"]
    marker = "red " if wanted == FAIL else "green"
    print(f"    [{marker}] {gate['gate']:<20s} {label:<44s} -> {got}")
    if got != wanted:
        failures.append(f"{gate['gate']} on {label}: wanted {wanted}, got {got} "
                        f"({gate['reason'] or 'no reason given'})")


def test_every_gate_fires_on_mutation() -> list[str]:
    """Each gate: mutate one input, watch it go red; restore it, watch it go green."""
    failures: list[str] = []
    fixture = synthetic_specimen()
    step = downsample_step(SYNTHETIC_PIXEL_UM)
    regions = build_regions(_quant.downsample(fixture["bf"], step))
    measured = specificity(fixture["fp"], regions, step, fixture["fp"].shape)
    info = regions["info"]
    ds_pixel = SYNTHETIC_PIXEL_UM * step
    band_width_um = info["band_width_ds"] * ds_pixel

    print("  mask_provenance")
    _expect(failures, "provenance auto", gate_mask_provenance("auto", None), FAIL)
    _expect(failures, "human but nobody named",
            gate_mask_provenance("human", None), FAIL)
    _expect(failures, "human, signed",
            gate_mask_provenance("human", "A. Drawer"), PASS)

    print("  two_drawers")
    _expect(failures, "one drawing", gate_two_drawers(1), FAIL)
    _expect(failures, "two drawings", gate_two_drawers(2), PASS)

    print("  drawer_agreement")
    _expect(failures, f"spread 0.514 > {DRAWER_TOLERANCE_LOG:.3f}",
            gate_drawer_agreement([1.386, 1.900]), FAIL)
    _expect(failures, f"spread 0.086 <= {DRAWER_TOLERANCE_LOG:.3f}",
            gate_drawer_agreement([1.386, 1.300]), PASS)

    print("  region_stability")
    wide = [{"parameter": "core_fraction", "value": v, "L": l}
            for v, l in zip((0.40, 0.55, 0.70), (0.90, 1.386, 1.60))]
    tight = [{"parameter": "core_fraction", "value": v, "L": l}
             for v, l in zip((0.40, 0.55, 0.70), (1.34, 1.386, 1.42))]
    _expect(failures, "L swings 0.700 across core_fraction",
            gate_region_stability(wide), FAIL)
    _expect(failures, "L swings 0.080 across core_fraction",
            gate_region_stability(tight), PASS)
    _expect(failures, "no sweep (hand-drawn mask)", gate_region_stability([]), NOT_EVALUATED)

    print("  hot_enrichment")
    masks = dict(measured["masks_full"])
    swapped = dict(masks)
    swapped["band"] = masks["off_target"]
    _expect(failures, "band label moved onto off-target tissue",
            gate_hot_enrichment(fixture["fp"], swapped), FAIL)
    _expect(failures, "band on the bright strip",
            gate_hot_enrichment(fixture["fp"], masks), PASS)

    print("  specimen_mask")
    _expect(failures, "mask covers 100% of the frame",
            gate_specimen_mask({**info, "specimen_area_fraction_of_frame": 1.0}), FAIL)
    _expect(failures, "mask covers 0.5% of the frame",
            gate_specimen_mask({**info, "specimen_area_fraction_of_frame": 0.005}), FAIL)
    _expect(failures, f"mask covers {info['specimen_area_fraction_of_frame']:.1%} of the frame",
            gate_specimen_mask(info), PASS)

    print("  head_cap")
    _expect(failures, "thickness cap classed 75% of the trunk as head",
            gate_head_cap({**info, "head_share_of_trunk": 0.75}), FAIL)
    _expect(failures, f"cap classed {info['head_share_of_trunk']:.1%} of the trunk as head",
            gate_head_cap(info), PASS)

    print("  yolk_rim")
    _expect(failures, "92.6% of the band on the yolk rim",
            gate_yolk_rim({**info, "band_share_hugging_yolk_rim": 0.926}), FAIL)
    _expect(failures, f"{info['band_share_hugging_yolk_rim']:.1%} on the yolk rim",
            gate_yolk_rim(info), PASS)

    print("  band_area_share")
    _expect(failures, "band is 70% of the axial trunk",
            gate_band_area_share({**info, "band_share_of_axial": 0.70}), FAIL)
    _expect(failures, f"band is {info['band_share_of_axial']:.1%} of the axial trunk",
            gate_band_area_share(info), PASS)

    print("  band_width")
    _expect(failures, "band 1.5 downsampled px wide",
            gate_band_width({**info, "band_width_ds": 1.5}, ds_pixel), FAIL)
    _expect(failures, f"band {info['band_width_ds']:.1f} downsampled px wide",
            gate_band_width(info, ds_pixel), PASS)

    print("  region_signal")
    tight = {"evaluated": True, "sham_sigma": 2.0, "n_placements": 40}
    loose = {"evaluated": True, "sham_sigma": 200.0, "n_placements": 40}
    absent = {"evaluated": False, "reason": "only 3 sham placements fit the background patch"}
    negative = {**measured["off_target"], "mean": -5.0}
    _expect(failures, "off-target mean -5 counts (log undefined)",
            gate_region_signal(measured["target"], negative, tight, tight, 6.0), FAIL)
    _expect(failures, "sham spread 200 counts -> a 1000-count floor",
            gate_region_signal(measured["target"], measured["off_target"],
                               loose, loose, 6.0), FAIL)
    _expect(failures, f"sham spread 2 counts against means "
                      f"{measured['target']['mean']:.0f} / "
                      f"{measured['off_target']['mean']:.0f}",
            gate_region_signal(measured["target"], measured["off_target"],
                               tight, tight, 6.0), PASS)
    _expect(failures, "too few sham placements to measure a floor",
            gate_region_signal(measured["target"], measured["off_target"],
                               absent, absent, 6.0), NOT_EVALUATED)
    _expect(failures, "the measured floor on the fixture itself",
            gate_region_signal(measured["target"], measured["off_target"],
                               measured["sham_target"], measured["sham_off_target"],
                               measured["noise_sigma"]), PASS)

    print("  debris_trim")
    _expect(failures, "trimming 0.1% moves L by 0.300",
            gate_debris_trim(1.386, 1.086), FAIL)
    _expect(failures, f"trimming 0.1% moves L by "
                      f"{abs(measured['L'] - measured['L_trimmed']):.4f}",
            gate_debris_trim(measured["L"], measured["L_trimmed"]), PASS)

    print("  quantile_sign")
    _expect(failures, "L +0.500 against L_q90 -0.300",
            gate_quantile_sign(0.5, -0.3), FAIL)
    _expect(failures, f"L {measured['L']:+.3f} against L_q90 {measured['L_q90']:+.3f}",
            gate_quantile_sign(measured["L"], measured["L_q90"]), PASS)

    print("  background_gradient")
    _expect(failures, "background spans 1400 counts, effect 170",
            gate_background_gradient({"span_across_embryo": 1400.0},
                                     {"mean": 1096.0}, {"mean": 926.0}), FAIL)
    _expect(failures, f"background spans "
                      f"{measured['background_info']['span_across_embryo']:.1f} counts",
            gate_background_gradient(measured["background_info"], measured["target"],
                                     measured["off_target"]), PASS)

    print("  saturation")
    clipped = fixture["fp"].copy()
    inside = np.nonzero(measured["masks_full"]["specimen"])
    clipped[inside[0][:20000], inside[1][:20000]] = 65535.0
    _expect(failures, "20000 in-specimen pixels at the container ceiling",
            gate_saturation(clipped, measured["masks_full"]["specimen"]), FAIL)
    _expect(failures, "no pixel at the ceiling",
            gate_saturation(fixture["fp"], measured["masks_full"]["specimen"]), PASS)

    print("  optical_section")
    _expect(failures, "43.0 um section against a 20 um band",
            gate_optical_section(43.0, 20.0), FAIL)
    _expect(failures, f"{optical_section_um(SYNTHETIC_NA):.1f} um section against a "
                      f"{band_width_um:.1f} um band",
            gate_optical_section(optical_section_um(SYNTHETIC_NA), band_width_um), PASS)
    _expect(failures, "no numerical aperture recorded",
            gate_optical_section(float("nan"), band_width_um), NOT_EVALUATED)

    return failures


def test_synthetic_specimen_recovers_its_own_answer() -> list[str]:
    """End to end on the synthetic specimen, with a signed mask and two drawers.

    If this refuses, the refusals on the real data mean nothing: a metric that
    cannot emit a number even when the answer is known is broken, not careful.

    The two drawer values here are the automatic L and a deliberately offset copy.
    A real run cannot reach this path: `main` refuses `--mask-provenance human`
    unless a mask file is supplied for the series.
    """
    failures: list[str] = []
    fixture = synthetic_specimen()
    record = _synthetic_record()
    step = downsample_step(SYNTHETIC_PIXEL_UM)
    regions = build_regions(_quant.downsample(fixture["bf"], step))
    measured = specificity(fixture["fp"], regions, step, fixture["fp"].shape)
    drawers = [measured["L"], measured["L"] - 0.08]

    row = measure_series(record, fixture["bf"], fixture["fp"],
                         {"n_planes_in_file": 1, "planes_used": 1, "z_span_um": float("nan")},
                         provenance="human", reviewed_by="selftest fixture",
                         drawer_values=drawers, run_sweep=False)

    print(f"    true L = ln(800/200) = {fixture['true_L']:.3f}")
    print(f"    measured L        = {row['L']:.4f}" if row["L"] is not None
          else "    measured L        = WITHHELD")
    print(f"    measured L_q90    = {row['L_q90']:.4f}" if row["L_q90"] is not None
          else "    measured L_q90    = WITHHELD")
    print(f"    target mean - background     = "
          f"{row['target_mean_minus_background']:.1f} counts "
          f"over {row['target_area_px']} px")
    print(f"    off-target mean - background = "
          f"{row['off_target_mean_minus_background']:.1f} counts "
          f"over {row['off_target_area_px']} px")
    print(f"    gates: {', '.join(row['gate_status'])}")

    if row["value_status"] != "MEASURED":
        failures.append(
            "the synthetic specimen was refused even though its answer is known: "
            + " | ".join(row["refusal_reasons"]))
        return failures

    recovery = row["L"] / fixture["true_L"]
    print(f"    recovery of the built-in ratio: {recovery:.1%}")
    print(f"    L_q90 / true L               : {row['L_q90'] / fixture['true_L']:.1%}")
    if row["L"] <= 0:
        failures.append(f"measured L {row['L']:.3f} is not positive on a specimen whose target "
                        "region is four times brighter than its off-target region")
    # The direction of the bias is the claim, so it is what gets asserted. The band
    # boundary cannot follow the truth closer than one downsampled pixel, and the
    # mixing that leaves in the region can only DILUTE the target, so L must land
    # BELOW the built-in value. An L above it would break the lower-bound claim.
    if row["L"] > fixture["true_L"] + 1e-9:
        failures.append(f"measured L {row['L']:.3f} exceeds the built-in {fixture['true_L']:.3f}; "
                        "the estimator is biased upward and is not a lower bound")
    if recovery < 0.50:
        failures.append(f"measured L recovers only {recovery:.1%} of the built-in ratio; the "
                        "dilution is larger than a one-pixel boundary error can explain")
    if row["L_q90"] <= row["L"]:
        failures.append(f"L_q90 {row['L_q90']:.3f} is not above L {row['L']:.3f}; the "
                        "pre-registered secondary is supposed to be biased upward by clonal dose "
                        "and by preferring the brightest pixels")
    return failures


def test_human_provenance_alone_does_not_open_a_hole() -> list[str]:
    """Declaring the mask human must not let a single drawing through.

    `region_stability` is NOT_EVALUATED for a hand-drawn mask because there is no
    core_fraction to vary. That would be an escape hatch if `two_drawers` did not
    fire, so this asserts that it does.
    """
    failures: list[str] = []
    fixture = synthetic_specimen()
    record = _synthetic_record()
    row = measure_series(record, fixture["bf"], fixture["fp"],
                         {"n_planes_in_file": 1, "planes_used": 1, "z_span_um": float("nan")},
                         provenance="human", reviewed_by="one person",
                         drawer_values=[1.386], run_sweep=False)
    print(f"    one drawing, human provenance -> {row['value_status']}, "
          f"{row['n_gates_failed']} gate(s) failed")
    if row["value_status"] != "REFUSED":
        failures.append("a single hand drawing was accepted; two_drawers did not fire")
    if row["L"] is not None:
        failures.append("L was published on a refused row")
    return failures


def test_regions_cannot_see_the_fluorescence_channel() -> list[str]:
    """No IDENTIFIER in the region-construction block may name the fluorescence channel.

    An argument list is not enough on its own: a later edit could pull the channel
    in through the module namespace. This tokenises the block between the two
    REGION CONSTRUCTION markers and inspects NAME tokens only, so the prose in the
    docstrings -- which has to discuss fluorescence -- does not trip it while a
    real variable would.
    """
    import io
    import tokenize

    failures: list[str] = []
    source = Path(__file__).read_text()
    start = source.index("# REGION CONSTRUCTION BEGINS")
    end = source.index("# REGION CONSTRUCTION ENDS")
    block = source[start:end]

    forbidden = {"fp", "gfp", "fluorescence", "fluor", "green", "signal", "measured"}
    names: set[str] = set()
    for token in tokenize.generate_tokens(io.StringIO(block).readline):
        if token.type == tokenize.NAME:
            names.add(token.string)
    hits = sorted(names & forbidden)
    print(f"    block is {len(block.splitlines())} lines, {len(names)} distinct identifiers, "
          f"forbidden: {hits or 'none'}")
    if hits:
        failures.append(f"the region-construction block uses the identifier(s) {hits}; a region "
                        "must not be reachable from the channel being measured")
    return failures


def test_sham_spread_measures_the_field_it_is_given() -> list[str]:
    """The sham spread must grow when the background field gets worse.

    A floor that returns the same number on a flat field and on a field full of
    gradient and debris would be a check that cannot fail. Three fields, same
    region shape, same placements: white noise only, then a gradient, then debris.
    """
    failures: list[str] = []
    rng = np.random.default_rng(3)
    shape = (600, 700)
    rows = np.arange(shape[0])[:, None]
    cols = np.arange(shape[1])[None, :]
    background = np.ones(shape, dtype=bool)
    background[250:350, 250:450] = False          # a "specimen" hole to exclude
    mask = np.zeros(shape, dtype=bool)
    mask[280:320, 260:440] = True                 # a ribbon, the shape of a band

    flat = rng.normal(0.0, 200.0, shape).astype(np.float32)
    gradient = flat + (0.9 * rows + 0.6 * cols).astype(np.float32)
    debris = flat.copy()
    for _ in range(40):
        y, x = rng.integers(0, shape[0] - 70), rng.integers(0, shape[1] - 70)
        debris[y:y + 70, x:x + 70] += 4000.0

    results = {}
    for case, field in (("white noise only", flat), ("plus a gradient", gradient),
                        ("plus debris", debris)):
        out = sham_region_spread(field, mask, background)
        results[case] = out
        print(f"    {case:<18s} placements {out.get('n_placements', 0):>4d}  "
              f"sham sigma {out.get('sham_sigma', float('nan')):>9.2f} counts")

    if not all(out.get("evaluated") for out in results.values()):
        failures.append("the sham measurement did not evaluate on one of the three fields")
        return failures
    if results["plus a gradient"]["sham_sigma"] <= results["white noise only"]["sham_sigma"]:
        failures.append("adding a gradient did not widen the sham spread")
    if results["plus debris"]["sham_sigma"] <= results["white noise only"]["sham_sigma"]:
        failures.append("adding debris did not widen the sham spread")

    # And it must refuse when the region cannot be placed on background at all.
    huge = np.ones(shape, dtype=bool)
    refused = sham_region_spread(flat, huge, background)
    print(f"    region as big as the frame: evaluated={refused.get('evaluated')} "
          f"({refused.get('reason', '')})")
    if refused.get("evaluated"):
        failures.append("a region the size of the frame was given a sham spread anyway")
    return failures


def test_fast_morphology_matches_scipy() -> list[str]:
    """`_dilate`, `_erode` and `_close` must be bit-identical to the naive form.

    The whole speedup rests on this. `skimage.morphology.disk(r)` is exactly the
    set of integer offsets within Euclidean distance r, so the distance transform
    should reproduce the naive result exactly rather than approximately. Radii 20,
    36 and 107 are the ones the reused code actually uses on these frames.
    """
    from scipy import ndimage as scipy_ndi
    from skimage.morphology import disk as scipy_disk

    failures: list[str] = []
    rng = np.random.default_rng(11)
    for shape in ((200, 240), (512, 612)):
        seeds = rng.random(shape) < 0.002
        mask = scipy_ndi.binary_dilation(seeds, structure=scipy_disk(7))
        mask[:5, :] = True  # force border contact, where the two could differ
        for radius in (2, 9, 15, 20, 36, 107):
            checks = {
                "dilate": np.array_equal(
                    scipy_ndi.binary_dilation(mask, structure=scipy_disk(radius)),
                    _dilate(mask, radius)),
                "erode": np.array_equal(
                    scipy_ndi.binary_erosion(mask, structure=scipy_disk(radius)),
                    _erode(mask, radius)),
                "close": np.array_equal(
                    scipy_ndi.binary_closing(mask, structure=scipy_disk(radius)),
                    _close(mask, radius)),
            }
            print(f"    {str(shape):<12s} radius {radius:>3d}: "
                  + "  ".join(f"{k}={v}" for k, v in checks.items()))
            for name, agreed in checks.items():
                if not agreed:
                    failures.append(f"_{name} disagrees with scipy at radius {radius} on {shape}")
    return failures


def test_reused_segmentation_is_reproduced_exactly() -> list[str]:
    """The faster specimen and yolk masks must equal `06_quantify`'s, bit for bit.

    `06_quantify.embryo_region` and `06_quantify.yolk_region` carry a measured
    record of how they fail on this batch. Reimplementing them for speed throws
    that record away unless the two agree exactly, so this asserts it rather than
    claiming it.
    """
    failures: list[str] = []
    fixture = synthetic_specimen()
    bf_ds = _quant.downsample(fixture["bf"], downsample_step(SYNTHETIC_PIXEL_UM))

    mine, _ = _specimen_mask(bf_ds)
    theirs, _ = _quant.embryo_region(bf_ds)
    same_specimen = bool(np.array_equal(mine, theirs))
    print(f"    specimen mask identical: {same_specimen} "
          f"({int((mine != theirs).sum())} differing px of {mine.size})")
    if not same_specimen:
        failures.append("the faster specimen mask differs from 06_quantify.embryo_region")

    my_yolk, _, _ = _yolk_mask(theirs, _quant.YOLK_CORE_FRACTION)
    their_yolk, _, _ = _quant.yolk_region(theirs)
    same_yolk = bool(np.array_equal(my_yolk, their_yolk))
    print(f"    yolk mask identical:     {same_yolk} "
          f"({int((my_yolk != their_yolk).sum())} differing px of {my_yolk.size})")
    if not same_yolk:
        failures.append("the faster yolk mask differs from 06_quantify.yolk_region")
    return failures


def test_the_sweep_actually_moves_the_regions() -> list[str]:
    """A sensitivity sweep whose settings all give the same region measures nothing."""
    failures: list[str] = []
    fixture = synthetic_specimen()
    sweep = sweep_regions(fixture["bf"], fixture["fp"], SYNTHETIC_PIXEL_UM)
    areas = {row["band_area_ds"] for row in sweep if not row["error"]}
    values = [row["L"] for row in sweep if np.isfinite(row["L"])]
    swing = max(values) - min(values) if len(values) > 1 else float("nan")
    print(f"    {len(sweep)} settings, {len(areas)} distinct band areas, "
          f"L from {min(values):.3f} to {max(values):.3f} (swing {swing:.3f})")
    if len(areas) < 2:
        failures.append("every sweep setting gave the same band area; the sweep is inert")
    if len(values) < 2:
        failures.append("the sweep produced fewer than two finite values of L")
    return failures


def test_segmentation_is_deterministic() -> list[str]:
    """Two runs on identical input must give identical masks.

    The earlier attempt recorded a yolk region of two different sizes on one
    specimen. This separates a non-deterministic segmenter from two different
    views, which need opposite fixes.
    """
    failures: list[str] = []
    fixture = synthetic_specimen()
    check = determinism_check(fixture["bf"], SYNTHETIC_PIXEL_UM)
    print(f"    per-mask agreement across two runs: {check['per_mask']}")
    if not check["deterministic"]:
        failures.append(f"segmentation is not deterministic: {check['per_mask']}")
    return failures


def test_withheld_values_are_empty_not_zero() -> list[str]:
    """A refused L must reach the CSV as an empty cell.

    A withheld number written as 0, or as NaN, is a number someone will plot.
    """
    failures: list[str] = []
    for value, wanted in ((None, ""), (float("nan"), ""), (float("inf"), ""), (0.0, "0")):
        got = _cell(value)
        print(f"    _cell({value!r}) -> {got!r}")
        if got != wanted:
            failures.append(f"_cell({value!r}) gave {got!r}, wanted {wanted!r}")
    return failures


def test_raw_tree_output_is_refused() -> list[str]:
    """Writing into either read-only acquisition tree must raise, not warn."""
    failures: list[str] = []
    for candidate in (DEFAULT_BASE / "raw", DEFAULT_BASE / "raw_lif" / "2026-08-10_thunder",
                      DEFAULT_BASE / "raw" / "anything"):
        try:
            refuse_raw_tree(candidate)
        except SystemExit:
            print(f"    refused {candidate}")
            continue
        failures.append(f"{candidate} was accepted as an output directory")
    try:
        refuse_raw_tree(DEFAULT_BASE / "specificity")
        print(f"    accepted {DEFAULT_BASE / 'specificity'}")
    except SystemExit:
        failures.append("the intended output directory was refused")
    return failures


def test_hint_table_agrees_with_the_curated_table() -> list[str]:
    """Every construct slug this module names must exist in `curation.csv`.

    Two constructs in the tracker share the alias `random` and are separated only
    by date, so a slug that has drifted is how a series gets labelled with the
    wrong construct.
    """
    failures: list[str] = []
    path = DEFAULT_BASE / "curation.csv"
    if not path.is_file():
        print(f"    {path} not present; NOT EVALUATED")
        return failures
    with path.open() as handle:
        curated = {row["construct_slug"] for row in csv.DictReader(handle)}
    for slug in sorted(set(HINT_TO_SLUG.values()) | set(PREDICTIONS)):
        present = slug in curated
        print(f"    {slug:<18s} in curation.csv: {present}")
        if not present:
            failures.append(f"slug {slug!r} is not in curation.csv; the hint table has drifted")
    return failures


def test_tolerances_come_from_the_predictions() -> list[str]:
    """The tolerances must be the panel's own contrasts, not round numbers."""
    failures: list[str] = []
    print(f"    largest panel contrast   1.725 - 1.559 = {LARGEST_PANEL_CONTRAST:.3f}")
    print(f"    unresolvable pair delta  1.725 - 1.716 = {UNRESOLVABLE_DELTA:.3f}")
    print(f"    stability tolerance      {STABILITY_TOLERANCE_LOG:.3f}")
    print(f"    drawer tolerance         {DRAWER_TOLERANCE_LOG:.3f}")
    if abs(STABILITY_TOLERANCE_LOG - LARGEST_PANEL_CONTRAST) > 1e-12:
        failures.append("the stability tolerance is no longer the largest panel contrast")
    if UNRESOLVABLE_DELTA >= STABILITY_TOLERANCE_LOG:
        failures.append("the tied pair is no longer inside the stability tolerance")
    return failures


SELFTESTS = (
    ("every gate fires on mutation", test_every_gate_fires_on_mutation),
    ("the synthetic specimen recovers its own answer",
     test_synthetic_specimen_recovers_its_own_answer),
    ("human provenance alone does not open a hole",
     test_human_provenance_alone_does_not_open_a_hole),
    ("regions cannot see the fluorescence channel",
     test_regions_cannot_see_the_fluorescence_channel),
    ("the sham spread measures the field it is given",
     test_sham_spread_measures_the_field_it_is_given),
    ("fast morphology matches scipy bit for bit", test_fast_morphology_matches_scipy),
    ("the reused segmentation is reproduced exactly",
     test_reused_segmentation_is_reproduced_exactly),
    ("the sweep actually moves the regions", test_the_sweep_actually_moves_the_regions),
    ("segmentation is deterministic", test_segmentation_is_deterministic),
    ("withheld values are empty, not zero", test_withheld_values_are_empty_not_zero),
    ("raw-tree output is refused", test_raw_tree_output_is_refused),
    ("the hint table agrees with the curated table",
     test_hint_table_agrees_with_the_curated_table),
    ("tolerances come from the predictions", test_tolerances_come_from_the_predictions),
)


def run_selftests() -> int:
    print("=" * 78)
    print("08_specificity self-test")
    print("=" * 78)
    total = 0
    for name, test in SELFTESTS:
        print(f"\n{name}")
        failures = test()
        total += len(failures)
        for failure in failures:
            print(f"    FAILED: {failure}")
        print(f"  -> {'PASS' if not failures else f'{len(failures)} FAILURE(S)'}")
    print("\n" + "=" * 78)
    print(f"{len(SELFTESTS)} test group(s), {total} failure(s)")
    print("=" * 78)
    return 1 if total else 0


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------


def _fmt(value: Any, digits: int = 3, blank: str = "WITHHELD") -> str:
    if value is None:
        return blank
    if isinstance(value, float):
        if not np.isfinite(value):
            return blank
        return f"{value:.{digits}f}"
    return str(value)


def print_report(rows: list[dict[str, Any]], class_members: dict[str, set[str]],
                 determinism: dict[str, dict[str, Any]], out_dir: Path) -> None:
    line = "-" * 100
    print("=" * 100)
    print("WITHIN-EMBRYO SPECIFICITY RATIO, Tol2 F0 IMAGING")
    print("=" * 100)
    print()
    print("The observable is L = ln[(F_T - Bhat(x_T)) / (F_O - Bhat(x_O))], F the MEAN counts over")
    print("the region and Bhat the background field at that region's own position in the frame.")
    print("The model-side quantity that matches L is log_gap, not T. Under Tol2 random integration")
    print("with mosaic copy number, absolute fluorescence is a property of construct x integration")
    print("site x copy number x cell, so predicted T has no image-side counterpart and nothing here")
    print("joins T to an image.")
    print()
    print("WHAT THIS PANEL CANNOT DO, INDEPENDENTLY OF ANY MEASUREMENT")
    print(f"  1. {PREDICTIONS['randomseed']['design']} and {PREDICTIONS['noto16c02']['design']} are")
    print(f"     predicted {UNRESOLVABLE_DELTA:.3f} log units apart "
          f"({UNRESOLVABLE_DELTA / PREDICTIONS['randomseed']['log_gap']:.1%}). No imaging assay")
    print("     separates that at any n.")
    print("  2. With three imaged designs the only testable proposition is 'c03 ranks lowest',")
    print("     which carries p = 1/3 under random ordering with a perfect instrument.")
    print("  3. Over the six notochord designs Spearman rho(T, log_gap) = 0.943, so this panel")
    print("     cannot distinguish the T hypothesis from the log_gap hypothesis even in principle.")
    print()

    print(line)
    print("OPTICS CLASSES: which series may be compared with which, from metadata alone")
    print(line)
    print("A class is instrument + pixel size + numerical aperture + fluorescence exposure. L")
    print("divides out exposure and gain, so those are not why the class is narrow. Resolution is:")
    print("the target band's dilution by the tissue beside it changes with how well the two are")
    print("separated, so L is a lower bound whose tightness moves with resolution.")
    print()
    print(f"  {'optics class':<44s} {'n series':>8s}  constructs")
    designs = {slug for slug, entry in PREDICTIONS.items() if entry["log_gap"] is not None}
    multi: list[str] = []
    design_pairs: list[str] = []
    for key in sorted(class_members):
        members = sorted(class_members[key])
        count = sum(1 for row in rows if row["optics_class"] == key)
        print(f"  {key:<44s} {count:>8d}  {', '.join(members)}")
        if len(members) > 1:
            multi.append(key)
            if len(set(members) & designs) > 1:
                design_pairs.append(key)
    print()
    print(f"  optics classes holding more than one construct:      {len(multi)}")
    for key in multi:
        print(f"      {key}: {', '.join(sorted(class_members[key]))}")
    print(f"  optics classes holding two PREDICTED designs:        {len(design_pairs)}")
    if not design_pairs:
        print()
        print("  So ZERO design-versus-design comparisons are available at matched optics in this")
        print("  batch. Every class that holds two constructs pairs a design against a control, and")
        print("  the controls carry no predicted log_gap. This follows from the acquisition")
        print("  metadata and needs no pixels.")
    print()

    print(line)
    print("PER-SERIES RESULT")
    print(line)
    header = (f"  {'series':<24s} {'construct':<16s} {'pred':>6s} {'L':>9s} {'F_T-B':>9s} "
              f"{'F_O-B':>9s} {'T px':>8s} {'O px':>8s} {'swing':>7s} {'fail':>4s}")
    print(header)
    for row in rows:
        print(f"  {str(row['series'])[:24]:<24s} {str(row['construct_slug'])[:16]:<16s} "
              f"{_fmt(row.get('predicted_log_gap'), 3, '--'):>6s} "
              f"{_fmt(row.get('L')):>9s} "
              f"{_fmt(row.get('target_mean_minus_background'), 1, '--'):>9s} "
              f"{_fmt(row.get('off_target_mean_minus_background'), 1, '--'):>9s} "
              f"{_fmt(row.get('target_area_px'), 0, '--'):>8s} "
              f"{_fmt(row.get('off_target_area_px'), 0, '--'):>8s} "
              f"{_fmt(row.get('region_stability_swing_log'), 3, '--'):>7s} "
              f"{row.get('n_gates_failed', 0):>4d}")
    print()
    print("  L is WITHHELD on every row above. `F_T-B` and `F_O-B` are the region means the")
    print("  withheld ratio would have used, printed so the refusal can be checked rather than")
    print("  taken on trust. `swing` is how far L moves across the region-parameter sweep.")
    print()

    print(line)
    print("REFUSAL REASONS, BY GATE")
    print(line)
    counts: dict[str, int] = {}
    for row in rows:
        for reason in row.get("refusal_reasons") or []:
            counts[reason.split(":", 1)[0]] = counts.get(reason.split(":", 1)[0], 0) + 1
    never: list[str] = []
    always: list[str] = []
    for gate in ALL_GATE_NAMES:
        fired = counts.get(gate, 0)
        print(f"  {gate:<22s} fired on {fired:>2d} of {len(rows)} series")
        if fired == 0:
            never.append(gate)
        elif fired == len(rows):
            always.append(gate)
    print()
    if never:
        print("  Fired on NO series here: " + ", ".join(never) + ".")
        print("  That is not evidence they are inert. Each is shown firing on a mutated input in")
        print("  `--selftest`, which is where a gate's ability to fail is demonstrated.")
    if always:
        print("  Fired on EVERY series here: " + ", ".join(always) + ".")
        print("  A gate that fires on all of them is reporting a property of the automatic region")
        print("  or of the batch, not distinguishing between specimens.")
    print()
    seen: set[str] = set()
    for row in rows:
        for reason in row.get("refusal_reasons") or []:
            gate = reason.split(":", 1)[0]
            if gate in seen:
                continue
            seen.add(gate)
            print(f"  [{gate}] {row['series']}")
            for chunk in _wrap(reason.split(":", 1)[1].strip(), 92):
                print(f"      {chunk}")
    print()

    print(line)
    print("REGION-PARAMETER SENSITIVITY")
    print(line)
    print("Every value below uses the RETIRED automatic band and is not publishable. The question")
    print("is narrow: does L move further when the region definition moves than it moves between")
    print("the constructs being compared?")
    print()
    print(f"  {'series':<24s} {'parameter':<16s} {'range of L':>22s} {'swing':>8s} "
          f"{'x panel contrast':>17s}")
    for row in rows:
        sweep = row.get("_sweep") or []
        by_parameter: dict[str, list[float]] = {}
        for entry in sweep:
            if np.isfinite(entry["L"]):
                by_parameter.setdefault(entry["parameter"], []).append(entry["L"])
        for parameter, values in by_parameter.items():
            if len(values) < 2:
                continue
            swing = max(values) - min(values)
            print(f"  {str(row['series'])[:24]:<24s} {parameter:<16s} "
                  f"{min(values):>10.3f} to {max(values):>8.3f} {swing:>8.3f} "
                  f"{swing / STABILITY_TOLERANCE_LOG:>16.1f}x")
    print()

    print(line)
    print("HOW MANY INDEPENDENT SAMPLES A REGION MEAN IS WORTH")
    print(line)
    print("The sham scan places the region's own shape on empty background and measures how far")
    print("its mean wanders. For a mean of N independent pixels of spread s the standard error is")
    print("s / sqrt(N), so N_eff = (s / measured spread)^2. A value near 1 means the region mean")
    print("carries the uncertainty of ONE measurement however many pixels it holds, because the")
    print("field varies on the scale of the region rather than of the pixel. Shading correction is")
    print("recorded OFF on all 20 Leica series.")
    print()
    print(f"  {'series':<24s} {'T px':>8s} {'pixel noise':>12s} {'naive SE':>9s} "
          f"{'measured':>9s} {'inflation':>10s} {'N_eff':>8s}")
    for row in rows:
        sham = row.get("target_sham_sigma")
        if sham is None or not np.isfinite(sham if isinstance(sham, float) else float("nan")):
            print(f"  {str(row['series'])[:24]:<24s} {_fmt(row.get('target_area_px'), 0, '--'):>8s} "
                  f"{_fmt(row.get('background_noise_sigma'), 1, '--'):>12s} "
                  f"{'--':>9s} {'not measured':>9s} {'--':>10s} {'--':>8s}")
            continue
        naive = row.get("naive_standard_error")
        inflation = sham / naive if naive else float("nan")
        print(f"  {str(row['series'])[:24]:<24s} {_fmt(row.get('target_area_px'), 0, '--'):>8s} "
              f"{_fmt(row.get('background_noise_sigma'), 1, '--'):>12s} "
              f"{_fmt(naive, 2, '--'):>9s} {_fmt(sham, 2, '--'):>9s} "
              f"{_fmt(inflation, 0, '--'):>9s}x "
              f"{_fmt(row.get('effective_independent_samples'), 1, '--'):>8s}")
    print()
    measured_n = [row["effective_independent_samples"] for row in rows
                  if isinstance(row.get("effective_independent_samples"), float)
                  and np.isfinite(row["effective_independent_samples"])]
    if measured_n:
        print(f"  N_eff measured on {len(measured_n)} of {len(rows)} series: median "
              f"{np.median(measured_n):.1f}, range {min(measured_n):.1f} to {max(measured_n):.1f}.")
        print("  Rows using the conservative largest-component fallback are marked in")
        print("  specificity.csv under `sham_shape_used`.")
    print()

    print(line)
    print("SEGMENTATION DETERMINISM")
    print(line)
    print("The earlier attempt recorded a yolk region of two different sizes on one specimen. Two")
    print("explanations fit: a non-deterministic segmenter, or two different views. They need")
    print("opposite fixes, so this separates them.")
    print()
    for series, check in determinism.items():
        print(f"  {series:<30s} deterministic={check['deterministic']}  "
              f"yolk inscribed radius {check['yolk_inscribed_radius_ds']:.2f} ds px, "
              f"area {check['yolk_area_ds']} ds px")
    print()

    print(line)
    print("PREDICTION BESIDE MEASUREMENT")
    print(line)
    print("No correlation coefficient is computed. Three points do not support one, and an")
    print("ordering that agreed would not be a validation.")
    print()
    print(f"  {'design':<26s} {'pred log_gap':>12s} {'pred T':>8s} {'measured L':>12s} "
          f"{'n series':>9s} {'status':>10s}")
    for slug in ("randomseed", "noto16c02", "noto16c03foxa2"):
        prediction = PREDICTIONS[slug]
        mine = [row for row in rows if row["construct_slug"] == slug]
        measured = [row["L"] for row in mine if row.get("L") is not None]
        status = "MEASURED" if measured else "WITHHELD"
        value = f"{np.mean(measured):.3f}" if measured else "WITHHELD"
        print(f"  {prediction['design']:<26s} {prediction['log_gap']:>12.3f} "
              f"{prediction['t']:>8.3f} {value:>12s} {len(mine):>9d} {status:>10s}")
    print()
    print("  pred T is printed to show what is NOT being tested. Under Tol2 it has no image-side")
    print("  counterpart, and commit 399da9a joined it to by-eye GFP-positive counts. That join")
    print("  tests nothing and should be withdrawn.")
    print()

    print(line)
    print("FILES")
    print(line)
    print(f"  {out_dir / 'specificity.csv'}")
    print(f"  {out_dir / 'region_sensitivity.csv'}")
    print(f"  {out_dir / 'specificity.provenance.json'}")
    print()


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        if current and sum(len(w) + 1 for w in current) + len(word) > width:
            lines.append(" ".join(current))
            current = []
        current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines or [""]


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--lif", default=str(DEFAULT_LIF))
    parser.add_argument("--out-dir", default=None,
                        help="default <base>/specificity; never inside raw/ or raw_lif/")
    parser.add_argument("--matched-planes", type=int, default=_quant.MATCHED_PLANES)
    parser.add_argument("--masks", default=None,
                        help="directory of hand-drawn target masks, one per series")
    parser.add_argument("--mask-provenance", choices=("auto", "human"), default="auto")
    parser.add_argument("--reviewed-by", default=None)
    parser.add_argument("--series", action="append", default=None,
                        help="limit to these series names; repeatable")
    parser.add_argument("--no-sweep", action="store_true",
                        help="skip the region-parameter sweep (leaves region_stability unevaluated)")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)

    if args.selftest:
        return run_selftests()

    if args.mask_provenance == "human":
        if not args.reviewed_by:
            logger.error("--mask-provenance human requires --reviewed-by <name>; nothing may claim "
                         "a person was involved without naming them")
            return 2
        if not args.masks:
            logger.error("--mask-provenance human requires --masks <dir> holding the drawings. "
                         "Declaring the provenance without supplying a mask would let the retired "
                         "automatic band be published under a person's name")
            return 2

    base = Path(args.base)
    out_dir = Path(args.out_dir) if args.out_dir else base / "specificity"
    refuse_raw_tree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = list(micromanager_records(base))
    handle = None
    lif_path = Path(args.lif)
    if lif_path.is_file():
        leica, handle = leica_records(lif_path)
        records.extend(leica)
    else:
        logger.warning("no Leica file at %s", lif_path)

    for record in records:
        record["optics_class"] = optics_class(record)
    if args.series:
        wanted = set(args.series)
        records = [r for r in records if r["series"] in wanted]

    class_members: dict[str, set[str]] = {}
    for record in records:
        class_members.setdefault(record["optics_class"], set()).add(
            record.get("construct_slug") or "unresolved")

    rows: list[dict[str, Any]] = []
    sensitivity: list[dict[str, Any]] = []
    determinism: dict[str, dict[str, Any]] = {}

    for record in records:
        logger.info("measuring %s / %s", record["instrument"], record["series"])
        try:
            if record["instrument"] == "micromanager":
                bf, fp, plane_info = read_micromanager_planes(record, args.matched_planes)
            else:
                bf, fp, plane_info = read_leica_planes(record)
        except Exception as error:
            logger.error("  could not read %s: %s", record["series"], error)
            rows.append({
                "instrument": record["instrument"], "series": record["series"],
                "construct_slug": record.get("construct_slug") or "",
                "optics_class": record["optics_class"], "value_status": "REFUSED",
                "n_gates_failed": 1,
                "refusal_reasons": [f"read failed: {type(error).__name__}: {error}"],
            })
            continue

        row = measure_series(
            record, bf, fp, plane_info,
            provenance=args.mask_provenance, reviewed_by=args.reviewed_by,
            drawer_values=[], run_sweep=not args.no_sweep)

        permitted, barred = permitted_comparisons(
            record, class_members, refused=row["value_status"] != "MEASURED")
        row["permitted_comparisons"] = permitted
        row["barred_comparisons"] = barred
        rows.append(row)

        for entry in row.get("_sweep") or []:
            sensitivity.append({
                "instrument": record["instrument"], "series": record["series"],
                "construct_slug": record.get("construct_slug") or "",
                "parameter": entry["parameter"], "value": entry["value"],
                "downsample_step": entry["downsample_step"],
                "provisional_L": entry["L"], "target_mean": entry["target_mean"],
                "off_target_mean": entry["off_target_mean"],
                "band_area_ds": entry["band_area_ds"],
                "off_target_area_ds": entry["off_target_area_ds"],
                "publishable": False, "why_not_publishable": NOT_PUBLISHABLE,
                "error": entry["error"],
            })

        if len(determinism) < 3:
            try:
                determinism[record["series"]] = determinism_check(bf, record.get("pixel_size_um"))
            except Exception as error:
                logger.warning("  determinism check failed on %s: %s", record["series"], error)

    write_csv(out_dir / "specificity.csv", SPECIFICITY_COLUMNS, rows)
    write_csv(out_dir / "region_sensitivity.csv", SENSITIVITY_COLUMNS, sensitivity)
    (out_dir / "specificity.provenance.json").write_text(json.dumps({
        "observable": "L = ln[(F_T - Bhat(x_T)) / (F_O - Bhat(x_O))], F the region MEAN",
        "model_side_counterpart": "log_gap, not T",
        "estimator": "mean of logs across specimens; pixels never pooled across specimens",
        "secondary_never_promoted": "L_q90 = ln[Q90(D over T) / Q50(D over O)]",
        "target_region": "axial trunk band; NOT the notochord; contains floor plate and neural "
                         "tube, so L is a LOWER BOUND on specificity",
        "off_target_region": "axial trunk outside the band and outside the guard ring",
        "refused_denominators": {
            "yolk": "brightest compartment in every view including the positive control "
                    "(1415.0 / 1635.4 / 680.1 against body 970.4 / 1110.6 / 296.8); no yolk label "
                    "exists among the oracle's 25 celltypes",
            "head_as_primary": "different depth, thickness and out-of-focus load; kept as a "
                               "pre-registered secondary only",
        },
        "parameters": {
            "band_core_fraction_swept_only": BAND_CORE_FRACTION,
            "yolk_core_fraction": YOLK_CORE_FRACTION,
            "guard_ring_ds": GUARD_RING_DS,
            "reference_ds_pixel_um": REFERENCE_DS_PIXEL_UM,
            "stability_tolerance_log": STABILITY_TOLERANCE_LOG,
            "drawer_tolerance_log": DRAWER_TOLERANCE_LOG,
            "trim_fraction": TRIM_FRACTION,
            "trim_tolerance_log": TRIM_TOLERANCE_LOG,
            "signal_k_sigma": SIGNAL_K_SIGMA,
            "emission_um": EMISSION_UM,
        },
        "tolerance_derivation": (
            f"stability and drawer tolerances are both {LARGEST_PANEL_CONTRAST:.3f}, the largest "
            f"predicted contrast on the panel (1.725 - 1.559). Derived from the predictions, never "
            f"from the images."),
        "gates": list(ALL_GATE_NAMES),
        "n_series": len(rows),
        "n_refused": sum(1 for row in rows if row["value_status"] != "MEASURED"),
        "determinism": determinism,
    }, indent=2, default=str))

    print_report(rows, class_members, determinism, out_dir)

    if handle is not None and hasattr(handle, "close"):
        try:
            handle.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
