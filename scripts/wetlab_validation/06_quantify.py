"""Stage 06: measure whether GFP concentrates in the notochord within each embryo.

WHAT THIS MEASURES
------------------
One number per field of view carries the result: `specificity_ratio`, the
background-subtracted GFP mean inside the notochord divided by the same mean
inside the rest of the same embryo. The ratio is a within-embryo comparison, so
it does not move with injection efficiency. Injected embryos are mosaic, so an
absolute GFP level tracks how much plasmid a given embryo received as much as it
tracks enhancer strength. A within-embryo ratio removes that term.

WHAT IT CANNOT MEASURE
----------------------
There is no negative control in this batch -- no minimal-promoter arm and no
scrambled arm -- so there is no measured GFP floor. The off-embryo patch this
script calls `background` is camera offset plus stray light. It is not a
biological baseline. A `specificity_ratio` above 1 says GFP is higher in the
notochord region than in the rest of that embryo. It does not say the design
works, and this script issues no verdict on the design.

N is 1 embryo per arm. Every number is reported per field of view. No
significance test is run and none should be added on this data.

THE ROI COMES FROM BRIGHTFIELD, NEVER FROM GFP
----------------------------------------------
Drawing the notochord from the GFP channel and then measuring GFP inside it
would manufacture the result. Every region here is segmented from
`BF_fluor_path` alone. GFP appears in the proposal overlay for human review, and
is labelled there as review-only; no GFP pixel enters any segmentation decision.

REGIONS
-------
Four, proposed automatically and meant to be corrected by a human:

  1 notochord   the deep central band of the trunk (see the warning below)
  2 body        the rest of the embryo, yolk removed (head included)
  3 yolk        the yolk sphere, segmented separately on purpose
  4 background  off-embryo, held away from the embryo by a halo margin

THE NOTOCHORD REGION IS NOT THE NOTOCHORD
-----------------------------------------
It is the central band of the trunk: every pixel whose depth below the body
surface is at least CORE_FRACTION of the local half-thickness. The notochord lies
in that band, and so does the neural tube directly above it, and in a thin tail
the band is most of the tail. Any specificity ratio computed from it is a LOWER
BOUND -- narrowing the band to the rod by hand can only raise it.

The band is side-agnostic on purpose. Placing the region at the notochord's true
dorsoventral position needs the dorsoventral axis, and that axis is not
recoverable from the brightfield on this batch. Three models were tried and the
failures are recorded in `notochord_core`, because each one lands on the wrong
tissue in a way a reader needs to know about. All three embryos are curled, so the
trunk lies across the yolk in projection and no amount of 2-D region arithmetic
separates them.

Two automatic diagnostics say when the band is not usable at all:
`core_share_hugging_yolk_rim` catches the band tracing the leftover ring of yolk
between the fitted yolk disc and the embryo outline, and `core_components`
catches it breaking into fragments. Where either fires, `mask_confidence` reads
"unusable without correction" and the ratio on that field of view should not be
read before a human fixes the mask.

`body` deliberately excludes the yolk so the yolk choice stays visible. The yolk
autofluoresces in the GFP channel and is not a target tissue. Counting it as
off-target GFP inflates the body mean and deflates the ratio; dropping it does
the opposite. Both variants are reported: `..._body_incl_yolk_...` and
`..._body_excl_yolk_...`. Neither is privileged.

Pixels between the embryo boundary and the background halo belong to no region.
A brightfield diffraction halo and GFP scatter both sit there, and either would
corrupt a background level measured across it.

THE DEPTH CONFOUND
------------------
`randomseed` was acquired over 16 z planes and `tbxta` over 11. Any projection
across all planes gives the deeper stack more chances at a bright voxel. Two
answers, both reported:

  * plane_set=matched11  first 11 planes of every stack. THE PRIMARY NUMBER.
  * plane_set=all        every plane. Secondary, listed for comparison.

The matched plane count and the first-11 selection follow 05_qc_render.py, so
the figures and these numbers describe the same voxels.

MEAN, NOT MAXIMUM
-----------------
The primary statistic is the mean over the z mean-projection inside the ROI. A
maximum projection is biased by depth: add planes and the maximum can only rise,
so it rewards the deeper stack even after the plane count is matched. A mean does
not. Rows with projection=max are reported alongside so the size of that bias is
visible, and they are secondary.

A mean over a mean-projection has its own weakness, stated rather than hidden:
planes far from focus are dimmer, so adding out-of-focus planes dilutes the mean
instead of inflating it. That pushes the all-plane rows down, not up.

PIXELS ARE NEVER INTERPOLATED
-----------------------------
Measurement runs on raw pixel values in the as-acquired frame. The lossless
`rot90_k` / `flip_lr` / `flip_ud` transforms from orientation.json are applied to
the overlay for legibility only, and `fine_angle_deg` is applied nowhere -- it
interpolates, which changes the values being measured. Masks are computed at
downsample 4 and expanded to full resolution by pixel replication, so the mask
is coarse but no image pixel is ever resampled.

HUMAN CORRECTION
----------------
The proposal is automatic and the notochord ribbon is the weakest part of it. A
curled trunk, mounting debris, or an unresolved dorsoventral call all degrade it,
and each is reported per field of view rather than smoothed over.

  * masks land in `<base>/quant/masks_<arm>_<embryo>_<position>.tif`, a uint8
    label image at full resolution in the as-acquired frame
  * the matching brightfield to paint on is `<base>/quant/bf_<...>.tif`
  * open both in napari or Fiji, correct the labels, keep the values 1-4, save
  * rerun with `--masks <dir>` to measure the corrected masks

`--masks` takes a directory and looks for the same file names. Any field of view
without a file there falls back to the automatic proposal, and the CSV records
which was used in `mask_source`.

USAGE
-----
    module load anaconda
    conda run -n viscy python scripts/wetlab_validation/06_quantify.py
    conda run -n viscy python scripts/wetlab_validation/06_quantify.py --masks /path/to/corrected
    conda run -n viscy python scripts/wetlab_validation/06_quantify.py \
        --fov tbxta/embryo3/Pos0 --perturb-notochord ventral \
        --out-name measurements_perturb_ventral.csv

WRITES ONLY UNDER <base>/quant/. This script never deletes or moves a file.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # headless node, DISPLAY unset

import matplotlib.pyplot as plt
import numpy as np
import tifffile
import zarr
from matplotlib.lines import Line2D
from scipy import ndimage as ndi
from skimage.filters import gaussian, threshold_otsu
from skimage.measure import label, regionprops
from skimage.morphology import disk, remove_small_objects, skeletonize


def _load_module(path: Path, name: str) -> Any:
    """Import a sibling script by file location.

    `import _io` cannot reach `_io.py`: `_io` is the CPython builtin behind the
    stdlib `io`, and builtin modules outrank every sys.path entry, so the import
    silently returns the stdlib module and fails on the first missing name.
    `04_orient.py` cannot be imported at all -- the name starts with a digit.
    Loading by location solves both.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_HERE = Path(__file__).resolve().parent
_io = _load_module(_HERE / "_io.py", "wetlab_validation_io")
_orient = _load_module(_HERE / "04_orient.py", "wetlab_validation_orient")

classify_channels = _io.classify_channels
discover_fovs = _io.discover_fovs
parse_mm_metadata = _io.parse_mm_metadata
probe_ome_tiff = _io.probe_ome_tiff

apply_lossless = _orient.apply_lossless
frame_edge_contact = _orient.frame_edge_contact
segment_embryo = _orient.segment_embryo

logger = logging.getLogger("wetlab_validation.quantify")

DEFAULT_BASE = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
SIDECAR_NAME = "orientation.json"
SELFTEST_DIRNAME = "_selftest"

# Fields of view that are NOT independent samples. Same embryo, two stage positions.
# Evidence, all measured: identical stage X (-3025.6) with stage Y 561.4 um apart;
# a brightfield row-shift cross-correlation peaking at 768 px, which leaves 1280 of
# 2048 rows shared; and a direct visual comparison of the aligned crops showing the
# same yolk, trunk and pose.
#
# The consequence is a reporting rule, enforced in `evaluate_gate` and `print_report`:
# never average these views, never quote them as n=2, never compute a spread across
# them. A spread between two views of one embryo measures framing, not biology.
NON_INDEPENDENT_VIEWS = {
    "tbxta/embryo3": {
        "fovs": ["tbxta/embryo3/Pos0", "tbxta/embryo3/Pos1"],
        "shared_rows_px": 1280,
        "frame_rows_px": 2048,
        "row_shift_px": 768,
        "stage_x_um": -3025.6,
        "stage_y_um": {"tbxta/embryo3/Pos0": 238.3, "tbxta/embryo3/Pos1": 799.7},
        "evidence": ("identical stage X, stage Y 561.4 um apart, brightfield row-shift "
                     "cross-correlation peak 0.450 at 768 px against a search p95 of 0.090, "
                     "and a direct visual comparison of the aligned crops"),
    },
}


def view_group(key: str) -> tuple[str | None, dict[str, Any] | None]:
    """Return the non-independent group this field of view belongs to, if any."""
    for name, group in NON_INDEPENDENT_VIEWS.items():
        if key in group["fovs"]:
            return name, group
    return None, None


ROLE_OF_ARM = {
    "tbxta": "POSITIVE CONTROL (known notochord driver)",
    "randomseed": "DESIGN UNDER TEST (optimised from a random seed)",
}
CONTROL_ARM = "tbxta"

# --------------------------------------------------------------------------
# Region labels
# --------------------------------------------------------------------------

LBL_UNASSIGNED = 0
LBL_NOTOCHORD = 1
LBL_BODY = 2
LBL_YOLK = 3
LBL_BACKGROUND = 4

LABEL_NAMES = {
    LBL_UNASSIGNED: "unassigned (halo / excluded)",
    LBL_NOTOCHORD: "notochord",
    LBL_BODY: "body (yolk removed)",
    LBL_YOLK: "yolk",
    LBL_BACKGROUND: "background (off-embryo)",
}
LABEL_COLOURS = {
    LBL_NOTOCHORD: "#ff2d95",   # magenta
    LBL_BODY: "#00e676",        # green
    LBL_YOLK: "#ffb300",        # amber
    LBL_BACKGROUND: "#29b6f6",  # blue
}

# --------------------------------------------------------------------------
# Parameters. Every one of these is a stated choice, not a measurement.
# --------------------------------------------------------------------------

DOWNSAMPLE = 4          # segmentation scale; matches 04_orient.py
MATCHED_PLANES = 11     # shallowest stack in the batch; matches 05_qc_render.py
TEXTURE_WINDOW = 9      # local-std window at DOWNSAMPLE, in downsampled px
SEAL_RADIUS = 20        # closing radius used to build the envelope that seals the yolk
HALO_MARGIN_DS = 15     # embryo dilation before background, in downsampled px (=60 full-res)
BACKGROUND_MIN_FRACTION = 0.05

YOLK_CORE_FRACTION = 0.90   # erosion depth, as a fraction of the inscribed radius
YOLK_MAX_AREA_FRACTION = 0.60
YOLK_MIN_CIRCULARITY = 0.70

TRUNK_THICK_FACTOR = 1.6    # drop tissue thicker than this * the typical half-thickness (head)

# The notochord region is the deep central band of the trunk: pixels whose depth
# below the body surface is at least CORE_FRACTION of the local half-thickness.
# 1.0 is the medial line and 0.0 the surface, so 0.55 keeps the middle 45% of the
# body thickness. It is a stated choice, not a measurement, and it is deliberately
# side-agnostic -- see notochord_core for why the dorsoventral call was abandoned.
CORE_FRACTION = 0.55
YOLK_RIM_MARGIN_DS = 10     # band pixels this close to the yolk boundary count as rim-hugging
YOLK_RIM_SHARE_LIMIT = 0.35  # above this share, the band is tracing the yolk, not the trunk

THRESHOLD_K_SIGMA = 5.0     # threshold = background median + K * robust sigma
GATE_K_SIGMA = 5.0
GATE_MIN_FRACTION = 0.10

# Mask-validity gate. A region claiming to localise the notochord must contain the
# GFP it claims to localise. `HOT_PERCENTILE` picks the brightest in-embryo GFP
# pixels; the region must hold at least `HOT_FRACTION_FLOOR` of them AND must not be
# depleted of them relative to its own area share (`HOT_ENRICHMENT_FLOOR`).
#
# The area-normalised criterion is the load-bearing one. A raw fraction alone would
# reject a small accurate mask and accept a large sloppy one: a region covering 40%
# of the embryo holds 40% of the bright pixels by chance.
HOT_PERCENTILE = 0.5
HOT_FRACTION_FLOOR = 0.20
HOT_ENRICHMENT_FLOOR = 1.0
# Two views of one embryo must not disagree about how much tissue the region covers.
CROSS_VIEW_AREA_RATIO_LIMIT = 2.0
# Below this, the control's own notochord/body ratio shows no enrichment, so there
# is no working reference to express the design arm as a fraction of.
GATE_MIN_REFERENCE = 1.05

MAD_TO_SIGMA = 1.4826

# Lateral calibration, INFERRED FROM TILE GEOMETRY rather than read from metadata.
# The metadata's 0.14 um/px is stale. This value comes from the stage travel between
# the two tbxta positions and the image shift that travel produces:
#   561.4 um of stage Y travel (Y=238.3 -> 799.7, X identical at -3025.6)
#   768 px of image shift, from normalized cross-correlation on the brightfield
#   -> 561.4 / 768 = 0.7310 um/px, and 3.45 um sensor pitch / 0.731 = 4.72x
# Verified here independently of the value's origin: with the smooth illumination
# field removed, the row-shift scan peaks at 0.450 at exactly 768 px against a
# search median of -0.003 and a 95th percentile of +0.090. Both column directions
# and the opposite row direction peak at noise (0.023 to 0.049).
PIXEL_SIZE_UM = 0.7310
PIXEL_SIZE_UNCERTAINTY_UM = 0.02
CAMERA_PITCH_UM = 3.45
INFERRED_MAGNIFICATION = CAMERA_PITCH_UM / PIXEL_SIZE_UM

CALIBRATION_NOTE = (
    f"Lateral calibration {PIXEL_SIZE_UM:.4f} um/px (+/- {PIXEL_SIZE_UNCERTAINTY_UM}), "
    f"about {INFERRED_MAGNIFICATION:.2f}x. INFERRED FROM TILE GEOMETRY, not read from "
    f"metadata: the metadata's 0.14 um/px is stale. Areas in um2 carry that inference. "
    f"NO SCALE BAR is drawn anywhere until a human confirms the objective with the wet lab."
)

BATCH_CAVEATS = [
    "N=1 embryo per arm. Numbers are per field of view. No significance test is run, "
    "and neither arm is claimed to beat the other.",
    "No negative control in this batch, so there is no measured GFP floor. `background` is "
    "camera offset plus stray light, not a biological baseline. Nothing absolute can be said "
    "about GFP level in either arm.",
    "Injected embryos are mosaic, so absolute GFP tracks injection efficiency as much as "
    "enhancer strength. Only the within-embryo ratio is interpretable across arms.",
    "Stage may not be matched between arms (OBSERVATION, recorded in orientation.json, not a "
    "measurement): the randomseed embryo looks more developed than the tbxta pair. Notochord "
    "size and expression timing would then differ, weakening cross-arm comparison on its own.",
    "The notochord region is the trunk's central band and is SIDE-AGNOSTIC: it uses no "
    "dorsoventral axis at all. Two earlier versions did -- one offset from a trunk medial axis, "
    "one measured inward from the dorsal surface -- and both are withdrawn because they landed on "
    "yolk periderm and on the dark yolk rim respectively. The dorsoventral call in "
    "orientation.json is graded LOW on all three fields of view with no human sign-off, which is "
    "why the current region avoids depending on it. The cost is that the band also contains the "
    "neural tube, so it is not the notochord.",
    "All three embryos are curled, so the trunk lies across the yolk in projection. Any part of "
    "the notochord hidden behind the yolk cannot be reached from a single projection and is "
    "missing from the notochord region.",
    f"THE EMBRYO IS CLIPPED IN EVERY FRAME. At {PIXEL_SIZE_UM:.4f} um/px the frame spans "
    f"{2048 * PIXEL_SIZE_UM / 1000:.2f} x {2448 * PIXEL_SIZE_UM / 1000:.2f} mm and a 2-3 dpf "
    "embryo is longer than that, so each tile truncates the animal. Every "
    "`fraction_..._above_threshold` is a fraction of the VISIBLE part of that region, not of the "
    "whole notochord, and every area in um2 is a visible area. This bounds the readout; it is not "
    "a footnote.",
    "tbxta/embryo3/Pos0 and Pos1 are two overlapping stage positions on ONE embryo, not two "
    "samples. They are never averaged and never quoted as n=2. They also cover different z "
    "ranges, so a difference between them is not biological.",
]


# --------------------------------------------------------------------------
# Filesystem guard
# --------------------------------------------------------------------------


def guarded_path(out_dir: Path, name: str) -> Path:
    """Resolve `name` inside `out_dir` and refuse anything that escapes it.

    Every write in this script goes through here. `raw/` is read-only and a
    resolved `..` has destroyed a shared directory on this pipeline before, so
    the check is on the resolved path, not on the string.
    """
    out_dir = out_dir.resolve()
    target = (out_dir / name).resolve()
    if out_dir != target.parent:
        raise ValueError(f"refusing to write outside {out_dir}: {target}")
    return target


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def _plane_reader(store: Any, axes: str, channel: int) -> tuple[Any, int]:
    """Return a per-plane accessor and the plane count for one channel."""
    if axes == "ZCYX":
        return (lambda i: np.asarray(store[i, channel])), int(store.shape[0])
    if axes == "CZYX":
        return (lambda i: np.asarray(store[channel, i])), int(store.shape[1])
    if axes == "CYX":
        return (lambda i: np.asarray(store[channel])), 1
    raise ValueError(f"unsupported axis order {axes!r}; extend this reader")


def read_projections(path: Path, channel: int, matched_planes: int) -> dict[str, Any]:
    """Return full-resolution mean and maximum projections over two plane sets.

    `_multifile=False` is mandatory. Without it a multi-file OME series follows
    its sibling stage positions and the array returned is a different embryo.

    Planes are read one at a time and folded into running accumulators, so peak
    memory is four full-frame float32 arrays rather than a whole stack.
    """
    with tifffile.TiffFile(path, _multifile=False) as handle:
        series = handle.series[0]
        store = zarr.open(series.aszarr(), mode="r")
        plane, n_planes = _plane_reader(store, series.axes, channel)
        count = min(matched_planes, n_planes)

        sum_all = None
        sum_matched = None
        max_all = None
        max_matched = None
        for index in range(n_planes):
            current = plane(index).astype(np.float32)
            sum_all = current.copy() if sum_all is None else sum_all + current
            max_all = current.copy() if max_all is None else np.maximum(max_all, current)
            if index < count:
                sum_matched = current.copy() if sum_matched is None else sum_matched + current
                max_matched = current.copy() if max_matched is None else np.maximum(max_matched, current)

    return {
        "n_planes": n_planes,
        "matched_planes": count,
        "axes": series.axes,
        ("matched11", "mean"): sum_matched / count,
        ("matched11", "max"): max_matched,
        ("all", "mean"): sum_all / n_planes,
        ("all", "max"): max_all,
    }


_FRAMEKEY_SPLIT = re.compile(r'"FrameKey-(\d+)-(\d+)-(\d+)"')
_Z_POSITION = re.compile(r'"ZPositionUm":\s*(-?[\d.]+)')


def plane_z_positions(metadata_path: Path | None) -> dict[int, float]:
    """Map z slice index to stage Z in um, from the Micro-Manager sidecar.

    The axial position matters here beyond bookkeeping. Matching the plane COUNT
    across arms equalises the axial SPAN, but not the absolute depth: the two
    tbxta positions were acquired over different z ranges, so their projections
    are different depth slabs of the same specimen and a difference between them
    is not biological.
    """
    if metadata_path is None or not metadata_path.is_file():
        return {}
    text = metadata_path.read_text(errors="replace")
    out: dict[int, float] = {}
    chunks = _FRAMEKEY_SPLIT.split(text)
    # split yields [prefix, frame, channel, slice, body, frame, channel, slice, body, ...]
    for i in range(1, len(chunks) - 3, 4):
        slice_index = int(chunks[i + 2])
        match = _Z_POSITION.search(chunks[i + 3])
        if match and slice_index not in out:
            out[slice_index] = float(match.group(1))
    return out


def z_range(z_by_plane: dict[int, float], indices: range) -> dict[str, Any]:
    """Axial range covered by a set of plane indices."""
    values = [z_by_plane[i] for i in indices if i in z_by_plane]
    if not values:
        return {"z_min_um": float("nan"), "z_max_um": float("nan"), "z_span_um": float("nan")}
    return {"z_min_um": min(values), "z_max_um": max(values),
            "z_span_um": max(values) - min(values)}


def downsample(image: np.ndarray, step: int) -> np.ndarray:
    """Subsample by striding. Takes real pixel values; interpolates nothing."""
    return image[::step, ::step]


def upsample_mask(mask: np.ndarray, step: int, shape: tuple[int, int]) -> np.ndarray:
    """Expand a downsampled mask by pixel replication, then crop to `shape`."""
    grown = np.repeat(np.repeat(mask, step, axis=0), step, axis=1)
    return grown[: shape[0], : shape[1]]


# --------------------------------------------------------------------------
# Segmentation: embryo
# --------------------------------------------------------------------------


def local_std(image: np.ndarray, size: int) -> np.ndarray:
    """Local standard deviation over a square window. A texture measure."""
    mean = ndi.uniform_filter(image, size)
    mean_square = ndi.uniform_filter(image * image, size)
    return np.sqrt(np.clip(mean_square - mean * mean, 0.0, None))


def embryo_region(bf: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Return the embryo mask, sealing the yolk interior that intensity alone loses.

    04_orient.segment_embryo thresholds `|BF - median|`, which draws a tight
    boundary and rejects the mounting debris in this batch. On tbxta/embryo3/Pos0
    it also loses the yolk interior: that yolk images as bright granular tissue
    whose level sits near the field median, so the deviation test fails across
    it and the yolk arrives as a notch open to the frame edge, which
    `binary_fill_holes` cannot close. Measured here: the embryo mask covered
    11.3% of that frame against 23.4% on its sibling Pos1.

    Losing the yolk interior is not cosmetic. It would leave the yolk inside
    `background`, and the yolk autofluoresces in the GFP channel, so the
    background level -- which every metric here subtracts -- would carry yolk
    signal.

    The fix adds texture-positive pixels back, but only inside a sealed envelope
    of the intensity mask. Debris outside the embryo can never be added, because
    it is outside the envelope. Texture alone was measured and rejected: on
    randomseed/embryo1/Pos0 it merged the mounting debris into the embryo and
    grew the mask from 26% to 37% of the frame.
    """
    notes: list[str] = []
    base, base_notes = segment_embryo(bf)
    notes.extend(base_notes)
    base_fraction = float(base.mean())

    envelope = ndi.binary_fill_holes(
        ndi.binary_closing(base, structure=disk(SEAL_RADIUS))
    )
    texture = gaussian(local_std(bf.astype(np.float64), TEXTURE_WINDOW), sigma=2)
    textured = texture > threshold_otsu(texture)

    mask = base | (envelope & textured)
    mask = ndi.binary_closing(mask, structure=disk(SEAL_RADIUS))
    mask = ndi.binary_fill_holes(mask)

    labels = label(mask)
    if labels.max() == 0:
        raise ValueError("no embryo found")
    components = sorted(regionprops(labels), key=lambda p: -p.area)
    mask = ndi.binary_fill_holes(labels == components[0].label)

    gained = float(mask.mean()) - base_fraction
    if gained > 0.005:
        notes.append(
            f"yolk seal added {gained:.1%} of the frame to the intensity mask "
            f"({base_fraction:.1%} -> {mask.mean():.1%}); check the overlay for spill"
        )
    if len(components) > 1:
        ratio = components[1].area / components[0].area
        if ratio > 0.2:
            notes.append(
                f"second object is {ratio:.0%} of the embryo area; debris or a second embryo "
                "may have been picked"
            )
    return mask, notes


def yolk_region(embryo: np.ndarray) -> tuple[np.ndarray, dict[str, Any], list[str]]:
    """Segment the yolk as the thick, round core of the embryo, grown back out.

    The yolk is the thickest part of the embryo by a wide margin, so the maximum
    of the distance transform lands on it once the mask holds the yolk interior.
    Eroding to `YOLK_CORE_FRACTION` of that radius keeps only the yolk core;
    dilating the core back by the same radius recovers the sphere without
    following the trunk, because the trunk is thinner than the erosion depth.

    Circularity and area fraction are reported, not enforced. A yolk that comes
    back non-circular is a flag for the human, not a reason to substitute a
    different answer silently.
    """
    notes: list[str] = []
    distance = ndi.distance_transform_edt(embryo)
    seed = np.unravel_index(int(np.argmax(distance)), distance.shape)
    radius = float(distance[seed])

    # Dilate by the SAME depth the erosion used. Dilating by the full inscribed
    # radius instead makes the region a disk of radius ~1.1r and then
    # `binary_fill_holes` seals the pocket between that disk and the trunk. That
    # over-grew the yolk to 64% and 76% of the embryo on two fields of view, and
    # the over-grown region cut the trunk in two, which left the axis running
    # along one fragment and the notochord ribbon covering a quarter of the body.
    depth = max(1, int(round(YOLK_CORE_FRACTION * radius)))
    core_labels = label(distance >= YOLK_CORE_FRACTION * radius)
    core = core_labels == core_labels[seed]
    grown = ndi.binary_dilation(core, structure=disk(depth)) & embryo
    mask = ndi.binary_fill_holes(grown)

    props = regionprops(label(mask))
    prop = max(props, key=lambda p: p.area)
    circularity = float(4 * np.pi * prop.area / (prop.perimeter ** 2)) if prop.perimeter else 0.0
    area_fraction = float(mask.sum() / max(embryo.sum(), 1))

    info = {
        "centre_yx": (int(seed[0]), int(seed[1])),
        "inscribed_radius_ds": radius,
        "area_ds": int(mask.sum()),
        "area_fraction_of_embryo": area_fraction,
        "circularity": circularity,
    }
    if circularity < YOLK_MIN_CIRCULARITY:
        notes.append(
            f"yolk circularity {circularity:.2f} below {YOLK_MIN_CIRCULARITY}; the yolk region "
            "has probably leaked along the trunk -- correct it before trusting the yolk variants"
        )
    if area_fraction > YOLK_MAX_AREA_FRACTION:
        notes.append(
            f"yolk covers {area_fraction:.0%} of the embryo, above {YOLK_MAX_AREA_FRACTION:.0%}; "
            "either the embryo is mostly yolk at this stage or the region has over-grown"
        )
    return mask, info, notes


# --------------------------------------------------------------------------
# Segmentation: trunk axis and the notochord ribbon
# --------------------------------------------------------------------------


def _sample(image: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> np.ndarray:
    """Nearest-neighbour sample. Never interpolates, and clamps at the border."""
    yi = np.clip(np.rint(ys).astype(int), 0, image.shape[0] - 1)
    xi = np.clip(np.rint(xs).astype(int), 0, image.shape[1] - 1)
    return image[yi, xi]


def local_thickness(region: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return depth below the surface, local half-thickness, and their ratio.

    `depth` is the distance from each pixel to the nearest pixel outside the
    region. `half_thickness` is the depth at the nearest point of the region's
    skeleton, which is the standard local-thickness definition: it answers "how
    thick is the body here", independently of how thick it is elsewhere. Their
    ratio is 1 on the medial line and 0 at the surface, so it is a scale-free
    coordinate across the body and needs no calibration -- which this batch does
    not have.
    """
    depth = ndi.distance_transform_edt(region)
    skeleton = skeletonize(region)
    if not skeleton.any():
        skeleton = region
    _, indices = ndi.distance_transform_edt(~skeleton, return_indices=True)
    half_thickness = depth[indices[0], indices[1]]
    relative_depth = np.zeros_like(depth)
    valid = half_thickness > 0
    relative_depth[valid] = np.clip(depth[valid] / half_thickness[valid], 0.0, 1.0)
    return depth, half_thickness, relative_depth


def notochord_core(
    trunk: np.ndarray, yolk: np.ndarray, core_fraction: float, thickness_factor: float
) -> tuple[np.ndarray, np.ndarray, dict[str, Any], list[str]]:
    """Propose the notochord as the deep central band of the trunk.

    WHY A CENTRAL BAND AND NOT A DORSAL RIBBON
    ------------------------------------------
    Placing the notochord at its true anatomical position needs the dorsoventral
    axis, and on these three fields of view that axis is not resolvable from the
    brightfield. Two attempts were made and both are recorded here because each
    failed in a way worth knowing.

    A medial axis of the trunk plus a dorsoventral offset failed because all
    three embryos are curled: the trunk lies across the yolk in projection, so
    cutting the yolk out of the embryo leaves the trunk in 3, 3 and 5 fragments,
    and the axis followed whatever rim survived. On tbxta/embryo3/Pos1 it put the
    ribbon on yolk periderm.

    Measuring inward from the body surface, with the dorsal side taken as the
    boundary beyond the yolk radius, failed on tbxta/embryo3/Pos0. There the yolk
    sits at one end rather than in the middle of the curl, so the entire boundary
    lies beyond the yolk radius, the ventral surface was classed dorsal too, and
    the band landed on the dark yolk rim -- caught by the brightfield control,
    which read 0.42 where it should read about 1.

    So the dorsoventral call is abandoned rather than guessed. The notochord sits
    near mid-depth of the trunk, and the deep central band of the trunk therefore
    contains it. That band needs no axis, no ordering and no side: it is defined
    per pixel from the local thickness.

    WHAT THIS COSTS
    ---------------
    The band is not the notochord. It also contains the neural tube, which lies
    immediately dorsal to it and is equally central in projection, and in a thin
    tail it is most of the tail. The specificity ratio built on it is therefore a
    LOWER BOUND on notochord specificity: any real notochord signal is diluted by
    whatever else shares the central band. A human narrowing the band to the rod
    itself can only raise the ratio.
    """
    notes: list[str] = []
    depth, half_thickness, relative_depth = local_thickness(trunk)

    core = trunk & (relative_depth >= core_fraction)

    # The head is the thickest part of the body once the yolk is gone, and it
    # holds no notochord. Cap the local thickness rather than trimming an axis by
    # arclength: that needs the anterior-posterior call, which orientation.json
    # grades LOW on two of the three fields of view.
    on_skeleton = half_thickness[skeletonize(trunk)] if skeletonize(trunk).any() else half_thickness[trunk]
    typical = float(np.median(on_skeleton)) if on_skeleton.size else 0.0
    thick = half_thickness > thickness_factor * typical
    dropped = int((core & thick).sum())
    core = core & ~thick

    core = ndi.binary_closing(core, structure=disk(2))
    core = remove_small_objects(core, 40, connectivity=2)
    if not core.any():
        raise ValueError("the central band came back empty; correct the masks by hand")

    # The yolk region is a disc fitted to the yolk, and the embryo mask reaches
    # past it, so a ring of yolk survives into `trunk`. The medial core of a ring
    # is a curve that follows the ring, which is a real and observed failure: the
    # band then traces the yolk boundary instead of the trunk. This measures it
    # directly rather than leaving the reader to spot it in the overlay.
    near_yolk = ndi.binary_dilation(yolk, structure=disk(YOLK_RIM_MARGIN_DS)) & ~yolk
    rim_share = float((core & near_yolk).sum() / max(core.sum(), 1))

    components = sorted(regionprops(label(core, connectivity=2)), key=lambda p: -p.area)
    info = {
        "core_fraction": core_fraction,
        "thickness_factor": thickness_factor,
        "half_thickness_median_ds": typical,
        "area_ds": int(core.sum()),
        "area_fraction_of_trunk": float(core.sum() / max(trunk.sum(), 1)),
        "components": len(components),
        "largest_share": float(components[0].area / max(core.sum(), 1)),
        "dropped_as_head_px": dropped,
        "mean_relative_depth": float(relative_depth[core].mean()),
        "share_hugging_yolk_rim": rim_share,
    }
    if rim_share > YOLK_RIM_SHARE_LIMIT:
        notes.append(
            f"{rim_share:.0%} of the notochord band lies within {YOLK_RIM_MARGIN_DS} downsampled px "
            "of the yolk boundary, above the "
            f"{YOLK_RIM_SHARE_LIMIT:.0%} limit. The band is tracing the ring of yolk left over "
            "between the fitted yolk disc and the embryo outline, not the core of the trunk. This "
            "proposal is NOT usable as a notochord region -- correct it by hand"
        )
    if info["area_fraction_of_trunk"] > 0.5:
        notes.append(
            f"the central band covers {info['area_fraction_of_trunk']:.0%} of the non-yolk tissue; "
            "the trunk is thin enough here that the band is most of it, so the ratio is close to 1 "
            "by construction and says little about the notochord"
        )
    if info["components"] > 4:
        notes.append(
            f"the central band came back in {info['components']} pieces, the largest worth "
            f"{info['largest_share']:.0%}; it is following thin tissue rather than a continuous rod"
        )
    return core, relative_depth, info, notes


def gfp_depth_profile(
    gfp_ds: np.ndarray, trunk: np.ndarray, relative_depth: np.ndarray
) -> dict[str, float]:
    """Where the GFP sits across the trunk, in the same depth coordinate as the band.

    REVIEW ONLY. This runs after segmentation is finished and its result feeds
    nothing. A human correcting the notochord mask needs to know whether GFP is
    central, which is notochord-like, or peripheral, which is not. A mismatch
    between this and the band is a result worth reporting, not a parameter worth
    tuning.

    Moving `--core-fraction` towards this number would define the region of
    interest from the channel being measured. Do not.
    """
    edges = np.arange(0.0, 1.0001, 0.05)
    values = gfp_ds[trunk]
    depths = relative_depth[trunk]
    means = np.array([
        values[(depths >= lo) & (depths < hi)].mean()
        if ((depths >= lo) & (depths < hi)).any() else np.nan
        for lo, hi in zip(edges[:-1], edges[1:])
    ])
    centres = 0.5 * (edges[:-1] + edges[1:])
    finite = np.isfinite(means)
    if not finite.any():
        return {"depth_at_max": float("nan"), "depth_weighted": float("nan"),
                "centre_over_surface": float("nan")}
    floor = float(np.nanmin(means))
    weights = np.where(finite, means - floor, 0.0)
    total = float(weights.sum())
    inner = means[finite][centres[finite] >= 0.6]
    outer = means[finite][centres[finite] <= 0.3]
    return {
        "depth_at_max": float(centres[finite][int(np.nanargmax(means[finite]))]),
        "depth_weighted": float((centres * weights).sum() / total) if total > 0 else float("nan"),
        "centre_over_surface": float(inner.mean() / outer.mean())
        if inner.size and outer.size and outer.mean() != 0 else float("nan"),
    }


def build_regions(
    bf_ds: np.ndarray, core_fraction: float, region_of_interest: str = "core"
) -> tuple[np.ndarray, dict[str, Any], dict[str, Any]]:
    """Propose all four regions from the brightfield alone, at DOWNSAMPLE.

    Returns the label image, a diagnostics dict, and the geometry the review-only
    GFP depth profile is computed against afterwards, outside this function, which
    keeps GFP out of every segmentation decision made here.
    """
    notes: list[str] = []
    diagnostics: dict[str, Any] = {}

    embryo, embryo_notes = embryo_region(bf_ds)
    notes.extend(embryo_notes)
    edge = frame_edge_contact(embryo)
    diagnostics["embryo_area_fraction_of_frame"] = float(embryo.mean())
    diagnostics["frame_edge"] = {"touching": edge["touching"], "near": edge["near"]}
    if edge["touching"] or edge["near"]:
        notes.append(
            f"embryo touches {edge['touching']} and comes near {edge['near']} of the frame edge; "
            "the clipped part of the body is missing from `body`, which biases the body mean"
        )

    yolk, yolk_info, yolk_notes = yolk_region(embryo)
    notes.extend(yolk_notes)
    diagnostics["yolk"] = yolk_info

    trunk = remove_small_objects(embryo & ~yolk, 200)
    components = sorted(regionprops(label(trunk)), key=lambda p: -p.area)
    if not components:
        raise ValueError("no tissue left after removing the yolk")
    diagnostics["trunk_area_fraction_of_embryo"] = float(trunk.sum() / max(embryo.sum(), 1))
    diagnostics["trunk_components"] = len(components)
    if len(components) > 1 and components[1].area > 0.15 * components[0].area:
        notes.append(
            f"the yolk overlaps the trunk in projection and splits the non-yolk tissue into "
            f"{len(components)} pieces, the second worth "
            f"{components[1].area / components[0].area:.0%} of the first. The central band is "
            "defined per pixel so it spans the pieces, but any notochord hidden behind the yolk "
            "cannot be reached from one projection"
        )

    core, relative_depth, core_info, core_notes = notochord_core(
        trunk, yolk, core_fraction, TRUNK_THICK_FACTOR)
    notes.extend(core_notes)

    if region_of_interest == "core":
        notochord = core
    elif region_of_interest == "shell":
        notochord = trunk & (relative_depth > 0) & (relative_depth <= 1.0 - core_fraction)
        notochord = remove_small_objects(notochord, 40, connectivity=2)
    elif region_of_interest == "head":
        _, half_thickness, _ = local_thickness(trunk)
        skeleton = skeletonize(trunk)
        typical = float(np.median(half_thickness[skeleton])) if skeleton.any() else 0.0
        notochord = trunk & (half_thickness > TRUNK_THICK_FACTOR * typical)
        notochord = remove_small_objects(notochord, 40, connectivity=2)
    else:
        raise ValueError(f"unknown region_of_interest {region_of_interest!r}")
    if not notochord.any():
        raise ValueError(f"the {region_of_interest} region came back empty")

    core_info["region_of_interest"] = region_of_interest
    diagnostics["notochord"] = core_info

    halo = ndi.binary_dilation(embryo, structure=disk(HALO_MARGIN_DS))
    background = ~halo
    diagnostics["background_area_fraction_of_frame"] = float(background.mean())
    if background.mean() < BACKGROUND_MIN_FRACTION:
        notes.append(
            f"background covers only {background.mean():.1%} of the frame; the background level "
            "and its spread rest on few pixels"
        )

    regions = np.zeros(bf_ds.shape, dtype=np.uint8)
    regions[background] = LBL_BACKGROUND
    regions[trunk] = LBL_BODY
    regions[yolk] = LBL_YOLK
    regions[notochord] = LBL_NOTOCHORD

    diagnostics["notes"] = notes
    return regions, diagnostics, {"trunk": trunk, "relative_depth": relative_depth}


def perturb_regions(
    bf_ds: np.ndarray, core_fraction: float, mode: str
) -> tuple[np.ndarray, dict[str, Any], dict[str, Any], str]:
    """Move the notochord label onto tissue it should not be on. A falsification test.

    A verification that cannot fail is not evidence, so both modes are built so
    the specificity ratio is free to stay flat and expose the metric as empty.

    `head` labels the thick tissue the central band excludes -- the head, once the
    yolk is gone. tbxta drives notochord and tailbud, not brain, so the head is
    the clearest GFP-negative tissue available in these frames.

    `shell` labels the outer layer of the same trunk instead of its centre:
    epidermis and the surface of the somites. Same tissue, complementary depth.

    Same embryo, same frame, same illumination, same background model in both.
    Only the anatomy under the label changes.
    """
    if mode not in ("head", "shell"):
        raise ValueError(f"unknown perturbation {mode!r}")
    moved, diagnostics, geometry = build_regions(bf_ds, core_fraction, region_of_interest=mode)
    description = {
        "head": ("the notochord label moved onto the thick tissue the central band excludes, "
                 "which is the head. tbxta drives notochord and tailbud, not brain"),
        "shell": ("the notochord label moved onto the outer shell of the same trunk "
                  f"(relative depth 0 to {1.0 - core_fraction:.2f}) instead of its central band, "
                  "so it covers epidermis and the surface of the somites"),
    }[mode]
    return moved, diagnostics, geometry, description


# --------------------------------------------------------------------------
# Measurement
# --------------------------------------------------------------------------


def robust_sigma(values: np.ndarray) -> float:
    """Sigma from the median absolute deviation. The mounting debris in this
    batch puts outliers in the off-embryo patch, and a standard deviation would
    follow them."""
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median)))
    return MAD_TO_SIGMA * mad


def noise_sigma(projection: np.ndarray, background: np.ndarray) -> float:
    """Pixel noise, from differences between neighbouring background pixels.

    A robust sigma of the background VALUES does not measure noise here. Both GFP
    frames carry a strong illumination gradient, and a spread taken across the
    whole off-embryo patch measures that gradient: on this batch it returned
    about 750 counts where the pixel noise is far smaller, which pushed the
    detection threshold to background + 3750 counts and failed every field of
    view including the positive control.

    Differencing adjacent pixels cancels any smooth gradient, so the MAD of the
    differences over sqrt(2) is the per-pixel noise.
    """
    both = background[:, :-1] & background[:, 1:]
    if not both.any():
        return float("nan")
    deltas = (projection[:, 1:].astype(np.float64) - projection[:, :-1])[both]
    return robust_sigma(deltas) / np.sqrt(2.0)


def fit_background_plane(
    projection: np.ndarray, background: np.ndarray, stride: int = 8
) -> tuple[np.ndarray, dict[str, float]]:
    """Fit a tilted plane to the off-embryo pixels and evaluate it over the frame.

    A scalar background cannot remove a gradient, and the gradient in this batch
    is larger than the effect being measured: the off-embryo median moves about
    1400 counts across frame quadrants while the notochord-to-body difference on
    the control is about 170. Subtracting a scalar therefore leaves a residual
    that depends on where in the frame a region happens to sit.

    First order only, and fitted with two trimming passes so debris does not pull
    it. The plane is evaluated under the embryo, which is an extrapolation across
    the masked-out region; `span_across_embryo` reports how many counts that
    extrapolation covers so the reader can judge it.
    """
    ys, xs = np.nonzero(background[::stride, ::stride])
    ys = ys * stride
    xs = xs * stride
    values = projection[ys, xs].astype(np.float64)
    design = np.stack([np.ones(ys.size), ys.astype(float), xs.astype(float)], axis=1)
    coefficients, *_ = np.linalg.lstsq(design, values, rcond=None)
    for _ in range(2):
        residual = values - design @ coefficients
        sigma = robust_sigma(residual)
        keep = np.abs(residual - np.median(residual)) < 3.0 * sigma if sigma > 0 else np.ones(
            residual.size, dtype=bool)
        if keep.sum() < 100:
            break
        coefficients, *_ = np.linalg.lstsq(design[keep], values[keep], rcond=None)

    rows = np.arange(projection.shape[0], dtype=np.float32)
    cols = np.arange(projection.shape[1], dtype=np.float32)
    surface = (float(coefficients[0])
               + float(coefficients[1]) * rows[:, None]
               + float(coefficients[2]) * cols[None, :]).astype(np.float32)
    residual = values - design @ coefficients
    embryo_surface = surface[~background]
    return surface, {
        "intercept": float(coefficients[0]),
        "slope_y": float(coefficients[1]),
        "slope_x": float(coefficients[2]),
        "residual_sigma": float(robust_sigma(residual)),
        "span_across_embryo": float(embryo_surface.max() - embryo_surface.min())
        if embryo_surface.size else 0.0,
    }


def background_stats(projection: np.ndarray, background: np.ndarray) -> dict[str, float]:
    """Level, spread, noise, and how much the level moves across the frame.

    The scalar level is the MEDIAN, not the mean: the randomseed field of view
    carries heavy mounting debris in the off-embryo patch and a mean would follow
    it. The mean is reported anyway because it was asked for, and the gap between
    the two is itself a debris measure.
    """
    values = projection[background]
    half_y, half_x = projection.shape[0] // 2, projection.shape[1] // 2
    quadrant_medians = []
    for ys, xs in ((slice(0, half_y), slice(0, half_x)), (slice(0, half_y), slice(half_x, None)),
                   (slice(half_y, None), slice(0, half_x)), (slice(half_y, None), slice(half_x, None))):
        patch = projection[ys, xs][background[ys, xs]]
        if patch.size:
            quadrant_medians.append(float(np.median(patch)))
    return {
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "spatial_sigma": robust_sigma(values),
        "noise_sigma": noise_sigma(projection, background),
        "std": float(values.std()),
        "n_pixels": int(values.size),
        "quadrant_spread": float(max(quadrant_medians) - min(quadrant_medians))
        if len(quadrant_medians) > 1 else 0.0,
    }


def measure_channel(
    projection: np.ndarray, regions: np.ndarray, subtract: bool, model: str
) -> dict[str, Any]:
    """Region means for one projection of one channel, plus the threshold counts.

    `subtract` is False for brightfield. Background subtraction is meaningful for
    a fluorescence channel, where the background is an additive offset under the
    signal. In brightfield the background is the bright transmitted field and the
    tissue is darker than it, so a subtracted brightfield mean is negative and
    its ratio is not interpretable. Brightfield ratios here are on raw values.
    """
    background = regions == LBL_BACKGROUND
    stats = background_stats(projection, background)

    plane_info: dict[str, float] = {}
    if not subtract:
        corrected = projection
        level_description = "none (raw values)"
    elif model == "scalar":
        corrected = projection - stats["median"]
        level_description = f"scalar, background median {stats['median']:.1f}"
    elif model == "plane":
        surface, plane_info = fit_background_plane(projection, background)
        corrected = projection - surface
        level_description = (f"tilted plane, slope_y {plane_info['slope_y']:+.3f} "
                             f"slope_x {plane_info['slope_x']:+.3f} counts/px")
    else:
        raise ValueError(f"unknown background model {model!r}")

    threshold = THRESHOLD_K_SIGMA * stats["noise_sigma"] if subtract else float("nan")

    masks = {
        "notochord": regions == LBL_NOTOCHORD,
        "body_excl_yolk": regions == LBL_BODY,
        "body_incl_yolk": (regions == LBL_BODY) | (regions == LBL_YOLK),
        "yolk": regions == LBL_YOLK,
        "background": background,
    }
    # `background_stats`, not `background`: the loop below writes a region entry
    # under every region name, and `background` is one of them.
    out: dict[str, Any] = {
        "background_stats": stats, "threshold": threshold, "model": model,
        "level_description": level_description, "plane": plane_info,
    }
    for name, mask in masks.items():
        if not mask.any():
            out[name] = {"mean_raw": float("nan"), "mean": float("nan"),
                         "fraction_above_threshold": float("nan"), "n_pixels": 0}
            continue
        out[name] = {
            "mean_raw": float(projection[mask].mean()),
            "mean": float(corrected[mask].mean()),
            "fraction_above_threshold": float((corrected[mask] > threshold).mean())
            if np.isfinite(threshold) else float("nan"),
            "n_pixels": int(mask.sum()),
        }
    return out


def mask_validity(gfp_projection: np.ndarray, regions: np.ndarray) -> dict[str, Any]:
    """Test whether the notochord region contains the GFP it claims to localise.

    THIS USES GFP, AND IT IS NOT CIRCULAR -- but only because it runs one way.
    Defining a region from GFP and then measuring GFP inside it manufactures the
    result. Testing a brightfield-derived region against GFP can only FALSIFY it:
    a region that claims to localise the signal must contain the signal, so
    failing this proves the region wrong. Passing it proves nothing -- a mask
    covering the whole embryo would pass the fraction test trivially, which is
    what the area-normalised criterion is for.

    The asymmetry is a rule, not a remark. This result must never be used to
    choose, tune or rank a mask, and `--core-fraction` must never be moved to make
    it pass. It gates the OUTPUT: when it fails, the ratio is withheld rather than
    printed with a warning beside it, because a number that is definitionally
    wrong should not reach a CSV column that someone later plots.

    Measured on this batch, tbxta/embryo3/Pos0: 16 of 25055 bright pixels fall in
    the region, 0.1%, while the region covers 27% of the embryo. That is not a
    marginal failure.
    """
    notochord = regions == LBL_NOTOCHORD
    embryo = notochord | (regions == LBL_BODY) | (regions == LBL_YOLK)
    if not embryo.any() or not notochord.any():
        return {"evaluated": False, "reason": "no embryo or no notochord region"}

    # Ranked WITHIN THE EMBRYO. Ranking over the whole frame instead lets off-embryo
    # pixels into the top 0.5% -- 8.5% of them on this batch -- and answers a
    # different question, because whether the notochord region holds the embryo's
    # brightest GFP does not depend on how bright the mounting medium is. The
    # whole-frame variant is computed too and reported beside it, because the two
    # differ by about 2x here and a reader comparing against a whole-frame number
    # needs to see both rather than conclude one of them is wrong.
    cutoff = float(np.percentile(gfp_projection[embryo], 100.0 - HOT_PERCENTILE))
    hot = embryo & (gfp_projection >= cutoff)
    n_hot = int(hot.sum())
    if n_hot == 0:
        return {"evaluated": False, "reason": "no bright pixels above the cutoff"}

    frame_cutoff = float(np.percentile(gfp_projection, 100.0 - HOT_PERCENTILE))
    frame_hot = gfp_projection >= frame_cutoff
    n_frame_hot = int(frame_hot.sum())
    frame_fraction = float((frame_hot & notochord).sum() / n_frame_hot) if n_frame_hot else float("nan")

    area_share = float(notochord.sum() / embryo.sum())
    hot_fraction = float((hot & notochord).sum() / n_hot)
    enrichment = hot_fraction / area_share if area_share > 0 else float("nan")

    reasons: list[str] = []
    if hot_fraction < HOT_FRACTION_FLOOR:
        reasons.append(
            f"only {hot_fraction:.1%} of the brightest {HOT_PERCENTILE}% of in-embryo GFP pixels "
            f"({int((hot & notochord).sum())} of {n_hot}) fall inside the notochord region, below "
            f"the {HOT_FRACTION_FLOOR:.0%} floor"
        )
    if np.isfinite(enrichment) and enrichment < HOT_ENRICHMENT_FLOOR:
        reasons.append(
            f"the region covers {area_share:.1%} of the embryo but holds {hot_fraction:.1%} of the "
            f"bright pixels, an enrichment of {enrichment:.3f}x -- it is DEPLETED of the signal it "
            f"claims to localise, by a factor of {1 / enrichment:.1f}" if enrichment > 0 else
            f"the region covers {area_share:.1%} of the embryo and holds {hot_fraction:.1%} of the "
            f"bright pixels: enrichment {enrichment:.3f}x"
        )
    return {
        "evaluated": True,
        "hot_percentile": HOT_PERCENTILE,
        "n_hot_pixels": n_hot,
        "hot_cutoff": cutoff,
        "hot_fraction_in_notochord": hot_fraction,
        "hot_fraction_in_body": float((hot & (regions == LBL_BODY)).sum() / n_hot),
        "hot_fraction_in_yolk": float((hot & (regions == LBL_YOLK)).sum() / n_hot),
        "notochord_area_share_of_embryo": area_share,
        "enrichment_over_chance": enrichment,
        "hot_fraction_in_notochord_whole_frame": frame_fraction,
        "n_hot_pixels_whole_frame": n_frame_hot,
        "passed": not reasons,
        "reasons": reasons,
    }


def cross_view_area_check(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Flag groups whose overlapping views disagree about the region's area share.

    Two stage positions on one embryo image much of the same tissue, so a large
    disagreement about how much of it the notochord region covers is mask
    instability and cannot be biology.
    """
    by_group: dict[str, dict[str, float]] = {}
    for row in rows:
        if not row["is_primary"]:
            continue
        key = f"{row['arm']}/{row['embryo']}/{row['position']}"
        name, group = view_group(key)
        if name and group and len(group["fovs"]) > 1:
            by_group.setdefault(name, {})[key] = row["core_area_fraction_of_trunk"]

    out: dict[str, list[str]] = {}
    for name, shares in by_group.items():
        values = [v for v in shares.values() if v and v > 0]
        if len(values) < 2:
            continue
        spread = max(values) / min(values)
        if spread > CROSS_VIEW_AREA_RATIO_LIMIT:
            detail = ", ".join(f"{k.rsplit('/', 1)[1]} {v:.1%}" for k, v in shares.items())
            message = (
                f"the notochord region covers a different share of the non-yolk tissue in each view "
                f"of {name} ({detail}), a spread of {spread:.1f}x above the "
                f"{CROSS_VIEW_AREA_RATIO_LIMIT:.0f}x limit. These views image much of the same "
                f"tissue, so this is mask instability and cannot be biology"
            )
            for key in shares:
                out.setdefault(key, []).append(message)
    return out


def ratio(numerator: float, denominator: float) -> float:
    """Guard the ratio. A body mean at or below background makes it meaningless."""
    if not np.isfinite(numerator) or not np.isfinite(denominator) or denominator <= 0:
        return float("nan")
    return numerator / denominator


# --------------------------------------------------------------------------
# Mask files
# --------------------------------------------------------------------------


def fov_key(record: dict[str, Any]) -> str:
    return f"{record['arm']}/{record['embryo']}/{record['position']}"


def fov_slug(record: dict[str, Any]) -> str:
    return f"{record['arm']}_{record['embryo']}_{record['position']}"


def write_masks(
    out_dir: Path, slug: str, regions_full: np.ndarray, bf_full: np.ndarray,
    sidecar_entry: dict[str, Any], diagnostics: dict[str, Any], prefix: str = "",
) -> dict[str, Path]:
    """Write the label image, the brightfield to paint on, and a provenance sidecar."""
    mask_path = guarded_path(out_dir, f"{prefix}masks_{slug}.tif")
    bf_path = guarded_path(out_dir, f"{prefix}bf_{slug}.tif")
    json_path = guarded_path(out_dir, f"{prefix}masks_{slug}.json")

    tifffile.imwrite(mask_path, regions_full.astype(np.uint8), compression="zlib")
    tifffile.imwrite(bf_path, bf_full.astype(np.uint16), compression="zlib")
    json_path.write_text(json.dumps({
        "labels": {str(k): v for k, v in LABEL_NAMES.items()},
        "frame": "as-acquired (raw). No rot90, no flip, no rotation applied.",
        "shape_yx": list(regions_full.shape),
        "segmented_from": "BF_fluor_path channel only; GFP never used",
        "segmentation_downsample": DOWNSAMPLE,
        "mask_expansion": "nearest-neighbour pixel replication; image pixels never resampled",
        "how_to_correct": (
            f"open {bf_path.name} and {mask_path.name} in napari or Fiji, edit the label values "
            "in place keeping 1=notochord 2=body 3=yolk 4=background 0=excluded, save the label "
            f"image under the same name, then rerun 06_quantify.py --masks {out_dir}"
        ),
        "parameters": {
            "texture_window": TEXTURE_WINDOW, "seal_radius": SEAL_RADIUS,
            "halo_margin_ds": HALO_MARGIN_DS, "yolk_core_fraction": YOLK_CORE_FRACTION,
            "core_fraction": diagnostics.get("notochord", {}).get("core_fraction"),
            "trunk_thick_factor": TRUNK_THICK_FACTOR,
            "region_of_interest": diagnostics.get("notochord", {}).get("region_of_interest"),
        },
        "diagnostics": {k: v for k, v in diagnostics.items() if k != "axis_path_ds"},
        "orientation_entry": {
            k: sidecar_entry.get(k) for k in
            ("rot90_k", "flip_lr", "flip_ud", "fine_angle_deg", "confidence",
             "confidence_per_axis", "review", "human_confirmed", "source")
        },
        "caveats": BATCH_CAVEATS + [CALIBRATION_NOTE],
    }, indent=2) + "\n")
    return {"masks": mask_path, "bf": bf_path, "json": json_path}


def load_masks(directory: Path, slug: str, shape: tuple[int, int]) -> np.ndarray | None:
    """Load a human-corrected label image, or return None if there is not one."""
    path = directory / f"masks_{slug}.tif"
    if not path.is_file():
        return None
    array = tifffile.imread(path)
    if array.shape != shape:
        raise ValueError(f"{path} has shape {array.shape}, expected {shape}")
    present = set(np.unique(array).tolist())
    unknown = present - set(LABEL_NAMES)
    if unknown:
        raise ValueError(f"{path} holds unknown label values {sorted(unknown)}")
    for required in (LBL_NOTOCHORD, LBL_BODY, LBL_BACKGROUND):
        if required not in present:
            raise ValueError(f"{path} has no {LABEL_NAMES[required]} pixels")
    return array.astype(np.uint8)


# --------------------------------------------------------------------------
# Overlay
# --------------------------------------------------------------------------


def draw_regions(axis: Any, regions: np.ndarray, notochord_linewidth: float) -> None:
    """Outline the regions over a brightfield panel, notochord last and filled.

    Order matters. The notochord band is a subset of the body, so the body
    contour traces the band's outline too; drawing the body afterwards hid the
    band under an identically shaped green line and made the band invisible in
    the first version of this figure. The band is what a human is being asked to
    judge, so it is drawn last, filled, and on top.

    The body is outlined as the whole embryo rather than as `body` alone, for the
    same reason: contouring a region with the band cut out of it fills the panel
    with internal lines that read as anatomy and are not.
    """
    embryo = (regions == LBL_BODY) | (regions == LBL_YOLK) | (regions == LBL_NOTOCHORD)
    if embryo.any():
        axis.contour(embryo, levels=[0.5], colors=[LABEL_COLOURS[LBL_BODY]], linewidths=1.4)
    if (regions == LBL_BACKGROUND).any():
        axis.contour(regions == LBL_BACKGROUND, levels=[0.5],
                     colors=[LABEL_COLOURS[LBL_BACKGROUND]], linewidths=1.0)
    if (regions == LBL_YOLK).any():
        axis.contour(regions == LBL_YOLK, levels=[0.5],
                     colors=[LABEL_COLOURS[LBL_YOLK]], linewidths=1.4)
    notochord = regions == LBL_NOTOCHORD
    if notochord.any():
        tint = np.zeros(notochord.shape + (4,), dtype=float)
        tint[notochord] = (1.0, 0.176, 0.584, 0.45)
        axis.imshow(tint, interpolation="nearest")
        axis.contour(notochord, levels=[0.5], colors=[LABEL_COLOURS[LBL_NOTOCHORD]],
                     linewidths=notochord_linewidth)


def stretch(image: np.ndarray, low: float = 0.5, high: float = 99.7) -> dict[str, float]:
    return {"vmin": float(np.percentile(image, low)), "vmax": float(np.percentile(image, high))}


def render_proposal(
    out_dir: Path, record: dict[str, Any], regions_full: np.ndarray, bf_full: np.ndarray,
    gfp_full: np.ndarray, entry: dict[str, Any], diagnostics: dict[str, Any],
    mask_source: str, prefix: str = "",
) -> Path:
    """Draw the proposal for human correction.

    The large panel is in the lossless-oriented frame, because head-left and
    dorsal-up is what a person can read. The editing panel next to it is in the
    as-acquired frame, which is the frame the label file is written in, so the
    human edits what they can also see. `fine_angle_deg` is applied to neither.

    GFP is shown, and labelled review-only. It is there so a reviewer can see
    where GFP falls relative to a brightfield ROI, which is a result. It never
    entered the segmentation.
    """
    rot, flr, fud = int(entry.get("rot90_k", 0)), bool(entry.get("flip_lr")), bool(entry.get("flip_ud"))
    bf_o = apply_lossless(bf_full, rot, flr, fud)
    gfp_o = apply_lossless(gfp_full, rot, flr, fud)
    reg_o = apply_lossless(regions_full, rot, flr, fud)

    noto = reg_o == LBL_NOTOCHORD
    rows, cols = np.nonzero(noto)
    pad = 220
    if rows.size:
        y0, y1 = max(0, rows.min() - pad), min(bf_o.shape[0], rows.max() + pad)
        x0, x1 = max(0, cols.min() - pad), min(bf_o.shape[1], cols.max() + pad)
    else:
        y0, y1, x0, x1 = 0, bf_o.shape[0], 0, bf_o.shape[1]

    fig = plt.figure(figsize=(23, 15.5))
    grid = fig.add_gridspec(2, 3, height_ratios=[1.0, 1.0], hspace=0.06, wspace=0.05)
    ax_main = fig.add_subplot(grid[:, 0:2])
    ax_raw = fig.add_subplot(grid[0, 2])
    ax_zoom = fig.add_subplot(grid[1, 2])

    ax_main.imshow(bf_o, cmap="gray", **stretch(bf_o))
    draw_regions(ax_main, reg_o, notochord_linewidth=2.4)
    for lbl in (LBL_NOTOCHORD, LBL_BODY, LBL_YOLK):
        mask = reg_o == lbl
        if mask.any():
            cy, cx = ndi.center_of_mass(mask)
            ax_main.text(cx, cy, LABEL_NAMES[lbl].split(" (")[0].upper(),
                         color=LABEL_COLOURS[lbl], fontsize=15, fontweight="bold",
                         ha="center", va="center",
                         bbox={"facecolor": "black", "alpha": 0.55, "pad": 3, "edgecolor": "none"})
    ax_main.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False,
                                    edgecolor="#ffffff", lw=1.2, ls=":"))
    ax_main.set_title(
        f"{fov_key(record)}   {ROLE_OF_ARM.get(record['arm'], 'role not recorded')}\n"
        f"BRIGHTFIELD, lossless orientation rot90_k={rot} flip_lr={flr} flip_ud={fud}; "
        f"fine_angle_deg={entry.get('fine_angle_deg')} NOT applied\n"
        f"regions segmented from BRIGHTFIELD ONLY   |   mask source: {mask_source}",
        fontsize=13,
    )

    ax_raw.imshow(bf_full, cmap="gray", **stretch(bf_full))
    draw_regions(ax_raw, regions_full, notochord_linewidth=1.4)
    ax_raw.set_title("EDITING FRAME: as-acquired, matches the label .tif\n"
                     "correct the mask here", fontsize=11)

    ax_zoom.imshow(gfp_o[y0:y1, x0:x1], cmap="gray", **stretch(gfp_o))
    zoom_noto = noto[y0:y1, x0:x1]
    if zoom_noto.any():
        ax_zoom.contour(zoom_noto, levels=[0.5], colors=[LABEL_COLOURS[LBL_NOTOCHORD]],
                        linewidths=1.6)
    ax_zoom.set_title("GFP, REVIEW ONLY -- no GFP pixel entered the segmentation\n"
                      "does the brightfield notochord outline contain the GFP?", fontsize=11)

    for ax in (ax_main, ax_raw, ax_zoom):
        ax.set_xticks([])
        ax.set_yticks([])

    ax_main.legend(
        handles=[Line2D([0], [0], color=LABEL_COLOURS[LBL_NOTOCHORD], lw=6,
                        label="notochord region (filled)"),
                 Line2D([0], [0], color=LABEL_COLOURS[LBL_BODY], lw=3, label="embryo outline"),
                 Line2D([0], [0], color=LABEL_COLOURS[LBL_YOLK], lw=3, label="yolk"),
                 Line2D([0], [0], color=LABEL_COLOURS[LBL_BACKGROUND], lw=3,
                        label="background (off-embryo)")],
        loc="upper right", fontsize=11, framealpha=0.85,
    )

    lines = [
        f"NOTOCHORD REGION = the deep central band of the trunk, region_of_interest="
        f"{diagnostics['notochord']['region_of_interest']}: every pixel whose depth below the body "
        f"surface is at least {diagnostics['notochord']['core_fraction']:.2f} of the local "
        f"half-thickness. It covers {diagnostics['notochord']['area_fraction_of_trunk']:.0%} of the "
        f"non-yolk tissue in {diagnostics['notochord']['components']} piece(s), at mean relative "
        f"depth {diagnostics['notochord']['mean_relative_depth']:.2f} (1.0 = medial line). Typical "
        f"half-thickness {diagnostics['notochord']['half_thickness_median_ds']:.0f} downsampled px.",
        "THIS BAND IS NOT THE NOTOCHORD. It is side-agnostic on purpose: the dorsoventral axis is "
        "not resolvable from the brightfield on these frames, so the band also contains the neural "
        "tube, which lies immediately dorsal and is equally central in projection. The specificity "
        "ratio built on it is a LOWER BOUND -- narrowing the band by hand can only raise it.",
        f"Yolk: circularity {diagnostics['yolk']['circularity']:.2f}, "
        f"{diagnostics['yolk']['area_fraction_of_embryo']:.0%} of the embryo, inscribed radius "
        f"{diagnostics['yolk']['inscribed_radius_ds']:.0f} downsampled px.",
        f"REVIEW ONLY, computed after segmentation and used by nothing: across the trunk, GFP peaks "
        f"at relative depth {diagnostics['gfp_profile_review_only']['depth_at_max']:.2f} with its "
        f"weighted centre at {diagnostics['gfp_profile_review_only']['depth_weighted']:.2f}, and the "
        f"central half of the trunk is "
        f"{diagnostics['gfp_profile_review_only']['centre_over_surface']:.2f}x the surface layer, "
        f"against the band's mean relative depth "
        f"{diagnostics['notochord']['mean_relative_depth']:.2f}. A centre-over-surface below 1.0 "
        f"means GFP sits at the SURFACE rather than centrally, which no notochord reporter should "
        f"give. If these disagree with the band, correct the mask. Do NOT move --core-fraction "
        f"towards the GFP; that would define the region of interest from the channel being measured.",
        CALIBRATION_NOTE,
    ]
    for note in diagnostics["notes"]:
        lines.append(f"FLAG: {note}")
    for caveat in BATCH_CAVEATS:
        lines.append(f"CAVEAT: {caveat}")
    fig.text(0.01, 0.005, "\n".join(_wrap(line, 195) for line in lines),
             fontsize=8.4, va="bottom", ha="left", family="DejaVu Sans")
    fig.subplots_adjust(bottom=0.24, top=0.94, left=0.01, right=0.99)

    path = guarded_path(out_dir, f"{prefix}proposal_{fov_slug(record)}.png")
    fig.savefig(path, dpi=105)
    plt.close(fig)
    return path


def cell(value: Any, width: int, precision: int = 3, blank: str = "WITHHELD") -> str:
    """Format a numeric cell, or the blank marker when the value was withheld.

    Suppressed columns hold an empty string, not a number, so every table that
    formats them has to expect one. A `:.3f` on an empty string raises, which is
    how this was found.
    """
    if value == "" or value is None:
        return f"{blank:>{width}}"
    try:
        return f"{float(value):>{width}.{precision}f}"
    except (TypeError, ValueError):
        return f"{str(value):>{width}}"


def _wrap(text: str, width: int) -> str:
    words, lines, current = text.split(), [], ""
    for word in words:
        if len(current) + len(word) + 1 > width:
            lines.append(current)
            current = "    " + word
        else:
            current = f"{current} {word}".strip() if current else word
    if current:
        lines.append(current)
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------

CSV_COLUMNS = [
    "arm", "embryo", "position", "role", "mask_source", "plane_set", "planes_used",
    "n_planes_in_file", "projection", "background_model", "is_primary",
    "embryo_group", "n_overlapping_views", "shared_rows_px", "independent_sample",
    "z_min_um", "z_max_um", "z_span_um",
    "gfp_notochord_mean", "gfp_body_excl_yolk_mean", "gfp_body_incl_yolk_mean",
    "gfp_yolk_mean", "gfp_background_mean", "gfp_background_median",
    "specificity_ratio_body_excl_yolk", "specificity_ratio_body_incl_yolk",
    "gfp_threshold", "gfp_background_noise_sigma", "gfp_background_spatial_sigma",
    "fraction_notochord_above_threshold", "fraction_body_excl_yolk_above_threshold",
    "fraction_yolk_above_threshold",
    "bf_notochord_mean_raw", "bf_body_excl_yolk_mean_raw", "bf_body_incl_yolk_mean_raw",
    "bf_yolk_mean_raw", "bf_background_median",
    "bf_contrast_ratio_body_excl_yolk", "bf_contrast_ratio_body_incl_yolk",
    "gfp_over_bf_contrast_excl_yolk",
    "notochord_px", "body_excl_yolk_px", "yolk_px", "background_px",
    "pixel_size_um_inferred", "notochord_area_um2", "body_excl_yolk_area_um2", "yolk_area_um2",
    "gfp_notochord_mean_raw", "gfp_background_quadrant_spread",
    "gfp_plane_span_across_embryo", "gradient_exceeds_effect",
    "notochord_region_validated", "ratio_suppressed", "ratio_suppressed_reason",
    "hot_fraction_in_notochord", "hot_fraction_in_body", "hot_fraction_in_yolk",
    "notochord_area_share_of_embryo", "hot_enrichment_over_chance", "n_hot_pixels",
    "hot_fraction_in_notochord_whole_frame",
    "region_of_interest", "core_fraction", "core_area_fraction_of_trunk", "core_components",
    "core_share_hugging_yolk_rim",
    "half_thickness_median_ds", "yolk_circularity", "trunk_components",
    "noto_mean_relative_depth", "gfp_depth_at_max_review_only",
    "gfp_depth_weighted_review_only", "gfp_centre_over_surface_review_only",
    "mask_confidence", "flags",
]

PRIMARY_PLANE_SET = "matched11"
PRIMARY_PROJECTION = "mean"
PRIMARY_BACKGROUND_MODEL = "plane"


def is_primary(plane_set: str, projection: str, model: str) -> bool:
    return (plane_set == PRIMARY_PLANE_SET and projection == PRIMARY_PROJECTION
            and model == PRIMARY_BACKGROUND_MODEL)


def build_row(
    record: dict[str, Any], mask_source: str, plane_set: str, planes_used: int,
    n_planes: int, projection: str, model: str, gfp: dict[str, Any], bf: dict[str, Any],
    diagnostics: dict[str, Any], gfp_u: dict[str, float], confidence: str,
    axial: dict[str, Any], validity: dict[str, Any],
) -> dict[str, Any]:
    noto = gfp["notochord"]["mean"]
    body_ex = gfp["body_excl_yolk"]["mean"]
    body_in = gfp["body_incl_yolk"]["mean"]
    effect = abs(noto - body_ex)
    spread = gfp["background_stats"]["quadrant_spread"]
    bf_ex = ratio(bf["notochord"]["mean_raw"], bf["body_excl_yolk"]["mean_raw"])
    gfp_ex = ratio(noto, body_ex)
    key = fov_key(record)
    group_name, group = view_group(key)
    area = PIXEL_SIZE_UM ** 2

    # The ratio is WITHHELD, not annotated, when the notochord region fails
    # validation. `blank` goes into the CSV so no later reader can plot a number
    # that does not describe the notochord.
    validated = bool(validity.get("evaluated") and validity.get("passed"))
    suppress_reasons = list(validity.get("reasons", []))
    if not validity.get("evaluated"):
        suppress_reasons.append(
            f"the mask-validity gate could not be evaluated: {validity.get('reason', 'unknown')}")
    blank = "" if not validated else None

    def held(value: Any) -> Any:
        """Return the value, or an empty cell when the region failed validation."""
        return blank if blank is not None else value

    return {
        "arm": record["arm"], "embryo": record["embryo"], "position": record["position"],
        "role": ROLE_OF_ARM.get(record["arm"], "role not recorded"),
        "mask_source": mask_source, "plane_set": plane_set, "planes_used": planes_used,
        "n_planes_in_file": n_planes, "projection": projection, "background_model": model,
        "is_primary": is_primary(plane_set, projection, model),
        "embryo_group": group_name or key,
        "n_overlapping_views": len(group["fovs"]) if group else 1,
        "shared_rows_px": group["shared_rows_px"] if group else 0,
        "independent_sample": group is None,
        "z_min_um": round(axial["z_min_um"], 1),
        "z_max_um": round(axial["z_max_um"], 1),
        "z_span_um": round(axial["z_span_um"], 1),
        "gfp_notochord_mean": round(noto, 3),
        "gfp_body_excl_yolk_mean": round(body_ex, 3),
        "gfp_body_incl_yolk_mean": round(body_in, 3),
        "gfp_yolk_mean": round(gfp["yolk"]["mean"], 3),
        "gfp_background_mean": round(gfp["background_stats"]["mean"], 3),
        "gfp_background_median": round(gfp["background_stats"]["median"], 3),
        "notochord_region_validated": validated,
        "ratio_suppressed": not validated,
        "ratio_suppressed_reason": " | ".join(suppress_reasons),
        "hot_fraction_in_notochord": round(validity.get("hot_fraction_in_notochord", float("nan")), 5)
        if validity.get("evaluated") else "",
        "hot_fraction_in_body": round(validity.get("hot_fraction_in_body", float("nan")), 4)
        if validity.get("evaluated") else "",
        "hot_fraction_in_yolk": round(validity.get("hot_fraction_in_yolk", float("nan")), 4)
        if validity.get("evaluated") else "",
        "notochord_area_share_of_embryo": round(
            validity.get("notochord_area_share_of_embryo", float("nan")), 4)
        if validity.get("evaluated") else "",
        "hot_enrichment_over_chance": round(validity.get("enrichment_over_chance", float("nan")), 4)
        if validity.get("evaluated") else "",
        "n_hot_pixels": validity.get("n_hot_pixels", "") if validity.get("evaluated") else "",
        "hot_fraction_in_notochord_whole_frame": round(
            validity.get("hot_fraction_in_notochord_whole_frame", float("nan")), 5)
        if validity.get("evaluated") else "",
        "specificity_ratio_body_excl_yolk": held(round(gfp_ex, 4)),
        "specificity_ratio_body_incl_yolk": held(round(ratio(noto, body_in), 4)),
        "gfp_threshold": round(gfp["threshold"], 3),
        "gfp_background_noise_sigma": round(gfp["background_stats"]["noise_sigma"], 3),
        "gfp_background_spatial_sigma": round(gfp["background_stats"]["spatial_sigma"], 3),
        "fraction_notochord_above_threshold": held(
            round(gfp["notochord"]["fraction_above_threshold"], 4)),
        "fraction_body_excl_yolk_above_threshold": round(gfp["body_excl_yolk"]["fraction_above_threshold"], 4),
        "fraction_yolk_above_threshold": round(gfp["yolk"]["fraction_above_threshold"], 4),
        "bf_notochord_mean_raw": round(bf["notochord"]["mean_raw"], 3),
        "bf_body_excl_yolk_mean_raw": round(bf["body_excl_yolk"]["mean_raw"], 3),
        "bf_body_incl_yolk_mean_raw": round(bf["body_incl_yolk"]["mean_raw"], 3),
        "bf_yolk_mean_raw": round(bf["yolk"]["mean_raw"], 3),
        "bf_background_median": round(bf["background_stats"]["median"], 3),
        "bf_contrast_ratio_body_excl_yolk": round(bf_ex, 4),
        "bf_contrast_ratio_body_incl_yolk": round(
            ratio(bf["notochord"]["mean_raw"], bf["body_incl_yolk"]["mean_raw"]), 4),
        "gfp_over_bf_contrast_excl_yolk": held(round(ratio(gfp_ex, bf_ex), 4)),
        "notochord_px": gfp["notochord"]["n_pixels"],
        "body_excl_yolk_px": gfp["body_excl_yolk"]["n_pixels"],
        "yolk_px": gfp["yolk"]["n_pixels"],
        "background_px": gfp["background"]["n_pixels"],
        "pixel_size_um_inferred": PIXEL_SIZE_UM,
        "notochord_area_um2": round(gfp["notochord"]["n_pixels"] * area, 1),
        "body_excl_yolk_area_um2": round(gfp["body_excl_yolk"]["n_pixels"] * area, 1),
        "yolk_area_um2": round(gfp["yolk"]["n_pixels"] * area, 1),
        "gfp_notochord_mean_raw": round(gfp["notochord"]["mean_raw"], 3),
        "gfp_background_quadrant_spread": round(spread, 3),
        "gfp_plane_span_across_embryo": round(gfp["plane"].get("span_across_embryo", float("nan")), 3)
        if gfp["plane"] else "",
        "gradient_exceeds_effect": bool(spread > effect) if np.isfinite(effect) else "",
        "region_of_interest": diagnostics["notochord"]["region_of_interest"],
        "core_fraction": diagnostics["notochord"]["core_fraction"],
        "core_area_fraction_of_trunk": round(diagnostics["notochord"]["area_fraction_of_trunk"], 3),
        "core_components": diagnostics["notochord"]["components"],
        "core_share_hugging_yolk_rim": round(
            diagnostics["notochord"]["share_hugging_yolk_rim"], 3),
        "half_thickness_median_ds": round(diagnostics["notochord"]["half_thickness_median_ds"], 1),
        "yolk_circularity": round(diagnostics["yolk"]["circularity"], 3),
        "trunk_components": diagnostics["trunk_components"],
        "noto_mean_relative_depth": round(diagnostics["notochord"]["mean_relative_depth"], 3),
        "gfp_depth_at_max_review_only": round(gfp_u["depth_at_max"], 3),
        "gfp_depth_weighted_review_only": round(gfp_u["depth_weighted"], 3),
        "gfp_centre_over_surface_review_only": round(gfp_u["centre_over_surface"], 3),
        "mask_confidence": confidence,
        "flags": " | ".join(diagnostics["notes"]),
    }


def grade_confidence(diagnostics: dict[str, Any], mask_source: str) -> str:
    """One word for how much to trust the notochord mask. Deliberately harsh.

    A mask that a human has corrected is not graded here at all -- the grade
    describes the automatic proposal.
    """
    # "human" is reserved for a run where a named person edited the masks. Nothing
    # else may claim it. An externally supplied mask whose provenance was not
    # asserted is "unverified", not "corrected" -- the same false-provenance trap
    # that had to be fixed in orientation.json.
    if mask_source.startswith("human:"):
        return f"human-corrected by {mask_source.split(':', 1)[1]} (not graded)"
    if mask_source != "auto":
        return "external mask, provenance UNVERIFIED (not graded)"
    reasons = 0
    if diagnostics["notochord"]["largest_share"] < 0.5:
        reasons += 1
    if diagnostics["notochord"]["area_fraction_of_trunk"] > 0.5:
        reasons += 1
    if diagnostics["yolk"]["circularity"] < YOLK_MIN_CIRCULARITY:
        reasons += 1
    if diagnostics["frame_edge"]["touching"] or diagnostics["frame_edge"]["near"]:
        reasons += 1
    if diagnostics["notochord"]["components"] > 4:
        reasons += 1
    if diagnostics["notochord"]["share_hugging_yolk_rim"] > YOLK_RIM_SHARE_LIMIT:
        reasons += 2  # this one alone makes the band unusable
    return {0: "low (unreviewed auto proposal)", 1: "low", 2: "very low"}.get(
        reasons, "unusable without correction")


# --------------------------------------------------------------------------
# Assay-validity gate
# --------------------------------------------------------------------------


def evaluate_gate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Decide whether the positive control worked, before the design is read.

    A field of view passes when the notochord GFP mean clears the background by
    GATE_K_SIGMA robust sigmas AND at least GATE_MIN_FRACTION of notochord pixels
    sit above the threshold. Both are evaluated on the primary rows only:
    plane_set=matched11, projection=mean.

    If no tbxta field of view passes, the experiment failed and the design arm is
    uninterpretable. There is no biological floor in this batch, so a design
    number without a working control would mean nothing.
    """
    primary = [r for r in rows if r["is_primary"]]
    per_fov = []
    for row in primary:
        if row["arm"] != CONTROL_ARM:
            continue
        margin = ratio(row["gfp_notochord_mean"], row["gfp_background_noise_sigma"])
        # The assay gate asks whether NOTOCHORD GFP clears the background. When the
        # notochord region failed validation the question has no subject, so the gate
        # is not evaluable on that view -- it cannot pass and it cannot fail.
        evaluable = bool(row["notochord_region_validated"])
        fraction = row["fraction_notochord_above_threshold"] if evaluable else float("nan")
        passed = bool(
            evaluable and np.isfinite(margin) and margin >= GATE_K_SIGMA
            and fraction >= GATE_MIN_FRACTION
        )
        per_fov.append({
            "fov": f"{row['arm']}/{row['embryo']}/{row['position']}",
            "gfp_notochord_mean_bgsub": row["gfp_notochord_mean"],
            "background_noise_sigma": row["gfp_background_noise_sigma"],
            "margin_in_sigma": round(margin, 2) if np.isfinite(margin) else None,
            "fraction_above_threshold": fraction if evaluable else None,
            "evaluable": evaluable,
            "not_evaluable_reason": "" if evaluable else row["ratio_suppressed_reason"],
            "specificity_ratio_body_excl_yolk": row["specificity_ratio_body_excl_yolk"],
            "specificity_ratio_body_incl_yolk": row["specificity_ratio_body_incl_yolk"],
            "mask_confidence": row["mask_confidence"],
            "mask_usable": "unusable" not in row["mask_confidence"],
            "passed": passed,
        })
    evaluable = [f for f in per_fov if f["evaluable"]]
    passing = [f for f in per_fov if f["passed"]]
    usable = [f for f in passing if f["mask_usable"]]

    # NO AVERAGING ACROSS CONTROL VIEWS. tbxta/embryo3/Pos0 and Pos1 are two stage
    # positions on ONE embryo sharing 1280 of 2048 rows, so a mean over them is a
    # mean over the same tissue counted twice and would read as n=2.
    #
    # The reference is ONE named view, and it is chosen on MASK QUALITY, which is
    # derived from the brightfield and is independent of the GFP ratio. Choosing the
    # view with the highest ratio instead would select on the outcome and bias the
    # reference upward -- with these two views that swing is 1.129 against 0.718.
    # If more than one view qualifies they are all reported and none is promoted,
    # because collapsing them is the averaging this rule forbids.
    reference_entry = usable[0] if len(usable) == 1 else None
    ambiguous_reference = [f["fov"] for f in usable] if len(usable) > 1 else []
    reference = reference_entry["specificity_ratio_body_excl_yolk"] if reference_entry else None
    reference_incl = reference_entry["specificity_ratio_body_incl_yolk"] if reference_entry else None
    groups = {view_group(f["fov"])[0] for f in per_fov}
    distinct_embryos = len({g for g in groups if g} | {
        f["fov"] for f in per_fov if view_group(f["fov"])[0] is None})
    return {
        "control_arm": CONTROL_ARM,
        "criterion": (f"notochord GFP mean >= {GATE_K_SIGMA} x background NOISE sigma AND "
                      f"fraction above threshold >= {GATE_MIN_FRACTION}"),
        "evaluated_on": (f"plane_set={PRIMARY_PLANE_SET}, projection={PRIMARY_PROJECTION}, "
                         f"background_model={PRIMARY_BACKGROUND_MODEL}"),
        "per_fov": per_fov,
        "n_control_fovs": len(per_fov),
        "n_evaluable": len(evaluable),
        "evaluable": bool(evaluable),
        "not_evaluable_reason": (
            "" if evaluable else
            "every control view's notochord region failed the mask-validity gate, so there is no "
            "notochord measurement to test against the background. The assay gate is NOT a fail -- "
            "it cannot be evaluated at all, and the design arm is uninterpretable until a human "
            "draws the region"),
        "n_passed": len(passing),
        "n_passed_with_usable_mask": len(usable),
        "passed": bool(passing),
        "provisional": bool(passing) and not usable,
        "provisional_reason": (
            "every control field of view that passed carries a notochord mask flagged unusable, so "
            "the pass says GFP is present somewhere inside that band, NOT that it is notochord GFP"
            if bool(passing) and not usable else ""),
        "pooling": ("none. Control views are not independent samples, so no mean, "
                    "spread or error bar is computed across them"),
        "reference_fov": reference_entry["fov"] if reference_entry else None,
        "reference_selected_by": ("the only passing view whose mask is not flagged unusable; "
                                 "mask quality comes from the brightfield, not from the ratio"),
        "reference_is_a_single_view": True,
        "reference_ambiguous_between": ambiguous_reference,
        "n_distinct_control_embryos": distinct_embryos,
        "reference_ratio_excl_yolk": reference,
        "reference_ratio_incl_yolk": reference_incl,
        "reference_shows_enrichment": bool(reference is not None and reference > GATE_MIN_REFERENCE),
        "reference_threshold": GATE_MIN_REFERENCE,
    }


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------


def sensitivity_verdict(
    rows: list[dict[str, Any]], baseline_csv: Path, perturbation: str
) -> list[str]:
    """Compare a perturbed run against the deliverable baseline, without claiming a pass.

    Moving the notochord label onto tissue that carries no notochord should lower
    the specificity ratio. That inference only holds if the UNPERTURBED region
    passed the mask-validity gate: a drop from a baseline that was never a
    notochord measurement demonstrates nothing, and a rise is equally
    uninterpretable rather than evidence of anything.
    """
    lines: list[str] = []
    if not baseline_csv.is_file():
        return [f"no baseline at {baseline_csv.name}; run without --perturb-notochord first, "
                "then the direction can be compared"]
    with baseline_csv.open(newline="") as handle:
        baseline = {f"{r['arm']}/{r['embryo']}/{r['position']}": r
                    for r in csv.DictReader(handle) if r["is_primary"] == "True"}

    for row in rows:
        if not row["is_primary"]:
            continue
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        before = baseline.get(fov)
        if before is None:
            lines.append(f"{fov}: not present in the baseline CSV")
            continue
        before_valid = before.get("notochord_region_validated") == "True"
        before_ratio = before.get("specificity_ratio_body_excl_yolk", "")
        after_ratio = row["specificity_ratio_body_excl_yolk"]

        if not before_valid or before_ratio == "":
            lines.append(
                f"{fov}: DIRECTION NOT DEMONSTRATED. The unperturbed notochord region failed the "
                f"mask-validity gate, so its ratio is withheld and there is no valid baseline to "
                f"move away from. A sensitivity check against an invalid region is uninterpretable "
                f"in either direction. Re-run this once a human mask exists.")
            continue
        if after_ratio == "" or after_ratio is None:
            lines.append(
                f"{fov}: baseline {float(before_ratio):.3f}, perturbed region itself REJECTED by the "
                f"mask-validity gate so its ratio is withheld. The perturbation did move the label "
                f"off the signal, which is the intended direction, but no number is emitted for it.")
            continue
        delta = float(after_ratio) - float(before_ratio)
        verdict = ("DROPPED as expected" if delta < 0 else
                   "ROSE, the OPPOSITE of the expected direction -- this is evidence the baseline "
                   "region is off-target, since moving the label improved the number")
        lines.append(f"{fov}: baseline {float(before_ratio):.3f} -> perturbed "
                     f"{float(after_ratio):.3f} ({delta:+.3f}) -- {verdict}")
    return lines


def print_report(
    rows: list[dict[str, Any]], gate: dict[str, Any], artefacts: dict[str, dict[str, Path]],
    csv_path: Path, perturbation: str | None, sensitivity: list[str] | None = None,
) -> None:
    say = print
    say("")
    say("=" * 108)
    say("STAGE 06  GFP SPECIFICITY WITHIN EMBRYOS")
    if perturbation:
        say(f"PERTURBATION RUN -- {perturbation}. These numbers are a falsification test, not a result.")
        say("A perturbation is only interpretable against a baseline whose region passed the")
        say("mask-validity gate. Where it did not, the direction is NOT demonstrated -- see below.")
    say("=" * 108)

    arms: dict[str, set[str]] = {}
    for row in rows:
        arms.setdefault(row["arm"], set()).add(f"{row['embryo']}/{row['position']}")
    say("")
    say("N per arm. EFFECTIVE N IS ONE EMBRYO PER ARM -- see the non-independence block below:")
    for arm, fovs in sorted(arms.items()):
        keys = [f"{arm}/{f}" for f in sorted(fovs)]
        names = {view_group(k)[0] or k for k in keys}
        say(f"  {arm:<12} {len(fovs)} view(s) {sorted(fovs)} = {len(names)} embryo   "
            f"{ROLE_OF_ARM.get(arm, 'role not recorded')}")

    groups_seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        name, group = view_group(f"{row['arm']}/{row['embryo']}/{row['position']}")
        if name:
            groups_seen[name] = group
    if groups_seen:
        say("")
        say("-" * 108)
        say("NON-INDEPENDENT FIELDS OF VIEW -- READ BEFORE THE TABLES")
        say("-" * 108)
        for name, group in groups_seen.items():
            shared = group["shared_rows_px"] / group["frame_rows_px"]
            say(f"{name}: {', '.join(group['fovs'])} are TWO STAGE POSITIONS ON ONE EMBRYO.")
            say(f"  They share {group['shared_rows_px']} of {group['frame_rows_px']} rows "
                f"({shared:.0%} of the frame), at a row shift of {group['row_shift_px']} px.")
            say(f"  Evidence: {group['evidence']}.")
            say("  These rows are reported SEPARATELY and are never averaged. No mean, spread,")
            say("  standard deviation or error bar is computed across them, and they are never")
            say("  quoted as n=2. A spread between two views of one embryo measures framing.")
            say("  They also cover DIFFERENT z ranges, listed per row below, so their projections")
            say("  are different depth slabs of the same specimen and a difference between them")
            say("  is not biological.")
        say("")
        say("EFFECTIVE N IS ONE EMBRYO PER ARM.")

    say("")
    say("-" * 108)
    say("ASSAY-VALIDITY GATE on the positive control, evaluated BEFORE the design arm is read")
    say("-" * 108)
    say(f"criterion: {gate['criterion']}")
    say(f"evaluated on: {gate['evaluated_on']}")
    for entry in gate["per_fov"]:
        if not entry["evaluable"]:
            say(f"  {entry['fov']:<26} NOT EVALUABLE -- the notochord region failed the "
                f"mask-validity gate, so 'notochord GFP' has no subject on this view")
            continue
        say(f"  {entry['fov']:<26} notochord GFP {entry['gfp_notochord_mean_bgsub']:>9.2f} "
            f"over noise sigma {entry['background_noise_sigma']:>7.2f} "
            f"= {entry['margin_in_sigma']:>8} sigma   "
            f"fraction>thr {entry['fraction_above_threshold']:.3f}   "
            f"-> {'PASS' if entry['passed'] else 'FAIL'}")
    if not gate["evaluable"]:
        say("")
        say("ASSAY GATE CANNOT BE EVALUATED. " + gate["not_evaluable_reason"] + ".")
        say("This is NOT the same as the experiment having failed: the images show a bright axial")
        say("GFP line. What failed is the automatic notochord region, so nothing here measures it.")
    elif not gate["passed"]:
        say("")
        say("GATE FAILED. No tbxta field of view shows notochord GFP above the background threshold.")
        say("The experiment did not work, so the design arm is UNINTERPRETABLE and no design")
        say("specificity number is reported here. measurements.csv still holds the measurements.")
    else:
        say(f"GATE PASSED on {gate['n_passed']}/{gate['n_control_fovs']} control VIEW "
            f"({gate['n_passed_with_usable_mask']} of them with a mask not flagged unusable), "
            f"covering {gate['n_distinct_control_embryos']} distinct control embryo.")
        say(f"Pooling: {gate['pooling']}.")
        if gate["reference_fov"]:
            say(f"reference = the single view {gate['reference_fov']}, NOT an average: "
                f"specificity_ratio {gate['reference_ratio_excl_yolk']:.3f} (body excluding yolk), "
                f"{gate['reference_ratio_incl_yolk']:.3f} (including).")
            say(f"chosen by {gate['reference_selected_by']}.")
        elif gate["reference_ambiguous_between"]:
            say(f"NO SINGLE REFERENCE: {len(gate['reference_ambiguous_between'])} passing views "
                f"have usable masks ({', '.join(gate['reference_ambiguous_between'])}) and they are "
                f"not independent, so they cannot be collapsed into one. Read them separately.")
        else:
            say("NO REFERENCE: every passing control view has a mask flagged unusable, so none of "
                "them can stand as a reference notochord measurement.")
        if gate["provisional"]:
            say("")
            say("GATE PASS IS PROVISIONAL. " + gate["provisional_reason"] + ".")
        if not gate["reference_shows_enrichment"]:
            say("")
            say(f"THE CONTROL SHOWS NO NOTOCHORD ENRICHMENT. Its own specificity_ratio is "
                f"{gate['reference_ratio_excl_yolk']:.3f}, at or below the "
                f"{gate['reference_threshold']} needed to call the notochord region enriched over "
                f"the rest of the embryo. A known notochord driver should give a ratio above 1, so "
                f"the notochord REGION is wrong rather than the biology: see the per-FOV flags. "
                f"There is therefore no working reference to express the design arm against, and "
                f"none is printed below.")

    say("")
    say("-" * 108)
    say("MASK-VALIDITY GATE -- does the notochord region contain the GFP it claims to localise?")
    say("-" * 108)
    say(f"Rule: of the brightest {HOT_PERCENTILE}% of in-embryo GFP pixels, the notochord region")
    say(f"must hold at least {HOT_FRACTION_FLOOR:.0%} AND must not be depleted relative to its own")
    say(f"area share (enrichment >= {HOT_ENRICHMENT_FLOOR}). This uses GFP to FALSIFY a brightfield")
    say("region, never to define or tune one, so it can only reject, never endorse.")
    say("Ranked within the embryo. The last column ranks over the whole frame instead, which lets")
    say("off-embryo pixels into the top 0.5% and roughly halves the share; it is reported so a")
    say("whole-frame number from elsewhere can be compared rather than mistaken for a discrepancy.")
    say(f"{'fov':<26}{'in noto':>9}{'in body':>9}{'in yolk':>9}{'noto area':>11}"
        f"{'enrich':>9}  {'verdict':<28}{'noto, whole frame':>18}")
    for row in rows:
        if not row["is_primary"]:
            continue
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        if row["hot_fraction_in_notochord"] == "":
            say(f"{fov:<26}   not evaluated")
            continue
        say(f"{fov:<26}{row['hot_fraction_in_notochord']:>8.2%} {row['hot_fraction_in_body']:>8.1%} "
            f"{row['hot_fraction_in_yolk']:>8.1%} {row['notochord_area_share_of_embryo']:>10.1%} "
            f"{row['hot_enrichment_over_chance']:>8.3f}  "
            f"{'PASS' if row['notochord_region_validated'] else 'REJECTED -- ratio withheld':<28}"
            f"{row['hot_fraction_in_notochord_whole_frame']:>17.2%}")
    say("")
    say("Where a region is REJECTED, specificity_ratio and the threshold fraction are WITHHELD from")
    say("the table and left EMPTY in measurements.csv. They are not printed with a caveat, because a")
    say("number that does not describe the notochord must not reach a column someone later plots.")

    say("")
    say("-" * 108)
    say(f"PRIMARY TABLE   plane_set={PRIMARY_PLANE_SET} (first 11 planes of every stack), "
        f"projection={PRIMARY_PROJECTION}, background={PRIMARY_BACKGROUND_MODEL}")
    say("-" * 108)
    header = (f"{'fov':<26}{'noto':>9}{'body-yk':>9}{'body+yk':>9}{'yolk':>9}"
              f"{'ratio-yk':>10}{'ratio+yk':>10}{'frac>thr':>9}{'BF ratio':>9}  conf")
    say(header)
    for row in rows:
        if not row["is_primary"]:
            continue
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        if row["ratio_suppressed"]:
            say(f"{fov:<26}{row['gfp_notochord_mean']:>9.2f}{row['gfp_body_excl_yolk_mean']:>9.2f}"
                f"{row['gfp_body_incl_yolk_mean']:>9.2f}{row['gfp_yolk_mean']:>9.2f}"
                f"{'WITHHELD':>10}{'WITHHELD':>10}{'WITHHELD':>9}"
                f"{row['bf_contrast_ratio_body_excl_yolk']:>9.3f}  {row['mask_confidence']}")
            continue
        say(f"{fov:<26}{row['gfp_notochord_mean']:>9.2f}{row['gfp_body_excl_yolk_mean']:>9.2f}"
            f"{row['gfp_body_incl_yolk_mean']:>9.2f}{row['gfp_yolk_mean']:>9.2f}"
            f"{row['specificity_ratio_body_excl_yolk']:>10.3f}"
            f"{row['specificity_ratio_body_incl_yolk']:>10.3f}"
            f"{row['fraction_notochord_above_threshold']:>9.3f}"
            f"{row['bf_contrast_ratio_body_excl_yolk']:>9.3f}  {row['mask_confidence']}")
    say("frac>thr is the fraction of the VISIBLE notochord region above threshold; the embryo is")
    say("clipped by the frame, so it is not a fraction of the whole notochord.")
    say("GFP columns are background-subtracted with the tilted-plane model. BF ratio is on raw")
    say("values -- brightfield tissue is darker than the field, so subtracting the field would")
    say("make the mean negative and the ratio meaningless.")

    say("")
    say("-" * 108)
    say("YOLK VARIANT x PLANE COUNT x PROJECTION x BACKGROUND MODEL, side by side")
    say("-" * 108)
    say(f"{'fov':<26}{'plane_set':<11}{'proj':<6}{'bg model':<9}"
        f"{'ratio body-yolk':>17}{'ratio body+yolk':>17}{'noto mean':>11}  primary")
    for row in rows:
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        say(f"{fov:<26}{row['plane_set']:<11}{row['projection']:<6}{row['background_model']:<9}"
            f"{cell(row['specificity_ratio_body_excl_yolk'], 17)}"
            f"{cell(row['specificity_ratio_body_incl_yolk'], 17)}"
            f"{cell(row['gfp_notochord_mean'], 11, 2)}  "
            f"{'<== PRIMARY' if row['is_primary'] else ''}")
    say("")
    say(f"PRIMARY = {PRIMARY_PLANE_SET} + {PRIMARY_PROJECTION} + {PRIMARY_BACKGROUND_MODEL}.")
    say("  plane_set: matched11 takes the first 11 planes of every stack. Verified from the")
    say("    stage metadata: that gives all three fields of view an axial span of exactly")
    say("    200 um (11 planes, 20 um step), so the 16-plane randomseed stack and the")
    say("    11-plane tbxta stacks project equal DEPTH. The absolute z differs between them,")
    say("    listed per field of view in the flags below, so equal span is not equal tissue.")
    say("    `all` is")
    save_note = ("    secondary: a deeper stack has more chances at a bright voxel.")
    say(save_note)
    say("  projection: a maximum rises with plane count even after the count is matched, so the")
    say("    max rows are shown only to expose the size of that bias. A mean does not.")
    say("  background model: a scalar cannot remove an illumination gradient, and the gradient")
    say("    here is larger than the effect. `scalar` rows show what a scalar would have given.")

    say("")
    say("-" * 108)
    say("BRIGHTFIELD CONTROL: the same regions on the brightfield channel")
    say("-" * 108)
    say("Brightfield should show NO notochord/body contrast comparable to GFP. If it does, the")
    say("'GFP specificity' is a segmentation or optical artefact instead of expression.")
    say(f"{'fov':<26}{'BF noto/body':>14}{'GFP noto/body':>15}{'GFP/BF':>10}")
    for row in rows:
        if not row["is_primary"]:
            continue
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        say(f"{fov:<26}{cell(row['bf_contrast_ratio_body_excl_yolk'], 14)}"
            f"{cell(row['specificity_ratio_body_excl_yolk'], 15)}"
            f"{cell(row['gfp_over_bf_contrast_excl_yolk'], 10)}")

    say("")
    say("-" * 108)
    say("BACKGROUND GRADIENT CHECK")
    say("-" * 108)
    for row in rows:
        if not row["is_primary"]:
            continue
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        effect = abs(row["gfp_notochord_mean"] - row["gfp_body_excl_yolk_mean"])
        say(f"{fov:<26} off-embryo median moves {row['gfp_background_quadrant_spread']:>8.2f} across "
            f"frame quadrants; notochord-body difference {effect:>8.2f}  -> "
            f"{'GRADIENT EXCEEDS THE EFFECT' if row['gradient_exceeds_effect'] else 'effect exceeds the gradient'}")
    say("A single scalar background cannot remove a gradient. Where the gradient exceeds the")
    say("effect, the ratio is not safe to read.")

    if gate["passed"] and gate["reference_shows_enrichment"] and gate["reference_fov"]:
        say("")
        say("-" * 108)
        say("DESIGN ARM AS A FRACTION OF THE WORKING CONTROL")
        say("-" * 108)
        for row in rows:
            if not row["is_primary"]:
                continue
            if row["arm"] == CONTROL_ARM:
                continue
            fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
            if "unusable" in row["mask_confidence"]:
                say(f"  {fov:<26} SUPPRESSED: its own notochord mask is flagged "
                    f"'{row['mask_confidence']}', so a ratio from it is not a notochord "
                    f"measurement and expressing it as a fraction of the control would give the "
                    f"number a standing it has not earned. Correct the mask, then rerun.")
                continue
            for variant, key in (("body excluding yolk", "reference_ratio_excl_yolk"),
                                 ("body including yolk", "reference_ratio_incl_yolk")):
                column = ("specificity_ratio_body_excl_yolk" if "excluding" in variant
                          else "specificity_ratio_body_incl_yolk")
                if row[column] == "" or row[column] is None:
                    say(f"  {fov:<26} {variant:<22} WITHHELD by the mask-validity gate")
                    continue
                fraction = ratio(float(row[column]) - 1.0, gate[key] - 1.0)
                say(f"  {fov:<26} {variant:<22} ratio {float(row[column]):.3f} vs control "
                    f"{gate[key]:.3f}  -> {fraction:.2f} of the control's excess over 1.0")
        say("N=1 embryo per arm. This is a description of two embryos, not a comparison of two")
        say("designs. No significance test was run and neither arm is claimed to beat the other.")

    say("")
    say("-" * 108)
    say("PER-FOV FLAGS")
    say("-" * 108)
    seen = set()
    for row in rows:
        fov = f"{row['arm']}/{row['embryo']}/{row['position']}"
        if fov in seen:
            continue
        seen.add(fov)
        say(f"{fov}   mask_confidence={row['mask_confidence']}   mask_source={row['mask_source']}")
        group_name, group = view_group(fov)
        if group_name:
            say(f"    NOT AN INDEPENDENT SAMPLE: one of {len(group['fovs'])} overlapping views of "
                f"{group_name} sharing {group['shared_rows_px']}/{group['frame_rows_px']} rows")
        say(f"    axial range of the measured planes: z {row['z_min_um']} to {row['z_max_um']} um, "
            f"span {row['z_span_um']} um")
        say(f"    region areas at {PIXEL_SIZE_UM:.4f} um/px (INFERRED from tile geometry): "
            f"notochord {row['notochord_area_um2']:.0f} um2, body excluding yolk "
            f"{row['body_excl_yolk_area_um2']:.0f} um2, yolk {row['yolk_area_um2']:.0f} um2")
        say(f"    notochord region = {row['region_of_interest']}, the central band at relative depth "
            f">= {row['core_fraction']}; it holds {row['core_area_fraction_of_trunk']:.0%} of the "
            f"non-yolk tissue in {row['core_components']} piece(s), mean relative depth "
            f"{row['noto_mean_relative_depth']:.2f} (1.0 = medial line)")
        say(f"    REVIEW ONLY, not used for segmentation: GFP across the trunk peaks at relative "
            f"depth {row['gfp_depth_at_max_review_only']:.2f}, weighted centre "
            f"{row['gfp_depth_weighted_review_only']:.2f}, and the central half of the trunk is "
            f"{row['gfp_centre_over_surface_review_only']:.2f}x the surface layer. Below 1.0 means "
            f"GFP is at the SURFACE, not central, which no notochord reporter should give -- correct "
            f"the mask, and do NOT tune --core-fraction to close the gap.")
        for flag in (row["flags"].split(" | ") if row["flags"] else []):
            say(f"    FLAG: {flag}")

    say("")
    say("-" * 108)
    say("CAVEATS THAT BOUND EVERY NUMBER ABOVE")
    say("-" * 108)
    for caveat in BATCH_CAVEATS:
        say(f"  * {caveat}")
    say(f"  * {CALIBRATION_NOTE}")

    if sensitivity is not None:
        say("")
        say("-" * 108)
        say("SENSITIVITY CHECK vs THE DELIVERABLE BASELINE")
        say("-" * 108)
        for line in sensitivity:
            say(f"  {_wrap(line, 104)}")

    say("")
    say("-" * 108)
    say("FILES")
    say("-" * 108)
    say(f"  measurements  {csv_path}")
    for key, paths in artefacts.items():
        say(f"  {key}")
        for name, path in paths.items():
            say(f"      {name:<9} {path}")
    say("")
    say("TO CORRECT A MASK: open the bf_*.tif and masks_*.tif pair in napari or Fiji, edit the")
    say("labels keeping 1=notochord 2=body 3=yolk 4=background 0=excluded, save the label image,")
    say("then rerun with --masks <directory holding the corrected masks_*.tif>.")
    say("")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--manifest", default=None, help="default: <base>/manifest.csv")
    parser.add_argument("--sidecar", default=None, help=f"default: <base>/{SIDECAR_NAME}")
    parser.add_argument("--quant-dir", default=None, help="default: <base>/quant")
    parser.add_argument("--raw-root", default=None,
                        help="default: <base>/raw. Read only, and only to find the "
                             "Micro-Manager sidecars that carry the stage z positions")
    parser.add_argument("--out-name", default="measurements.csv",
                        help="CSV file name inside the quant directory")
    parser.add_argument("--fov", action="append", default=None,
                        help="restrict to arm/embryo/Position; repeatable")
    parser.add_argument("--masks", default=None,
                        help="directory holding corrected masks_<arm>_<embryo>_<Pos>.tif; a field "
                             "of view without a file there falls back to the auto proposal")
    parser.add_argument("--mask-provenance", choices=["unverified", "human"], default="unverified",
                        help="who made the masks in --masks. `human` requires --reviewed-by and is "
                             "the ONLY value that lets the output claim a person was involved. "
                             "Anything else writes 'provenance UNVERIFIED' and routes the output to "
                             "the _selftest subdirectory (default: unverified)")
    parser.add_argument("--reviewed-by", default=None,
                        help="name of the person who edited the masks; required with "
                             "--mask-provenance human")
    parser.add_argument("--perturb-notochord", choices=["head", "shell"], default=None,
                        help="falsification test: move the notochord label onto tissue it should "
                             "not be on and remeasure. `head` uses the thick tissue the band "
                             "excludes, `shell` uses the outer layer of the same trunk. Writes "
                             "under a perturb_ prefix")
    parser.add_argument("--core-fraction", type=float, default=CORE_FRACTION,
                        help=f"depth below the body surface, as a fraction of the local "
                             f"half-thickness, at which the notochord band starts. 1.0 is the "
                             f"medial line and 0.0 the surface (default {CORE_FRACTION})")
    parser.add_argument("--matched-planes", type=int, default=MATCHED_PLANES)
    parser.add_argument("--no-overlays", action="store_true")
    parser.add_argument("--log-level", default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)

    base = Path(args.base)
    manifest_path = Path(args.manifest) if args.manifest else base / "manifest.csv"
    sidecar_path = Path(args.sidecar) if args.sidecar else base / SIDECAR_NAME
    quant_dir = Path(args.quant_dir) if args.quant_dir else base / "quant"

    if args.mask_provenance == "human" and not args.reviewed_by:
        logger.error("--mask-provenance human requires --reviewed-by <name>; nothing may claim a "
                     "person was involved without naming them")
        return 2

    # Test runs never land beside the deliverable. A file called
    # `measurements_corrected.csv` next to `measurements.csv` was read as a
    # human-corrected result and quoted downstream; it was a scratch run.
    is_selftest = bool(args.perturb_notochord) or (
        args.masks is not None and args.mask_provenance != "human")
    if is_selftest:
        quant_dir = quant_dir / SELFTEST_DIRNAME
        logger.info("self-test run: writing to %s, not to the deliverable directory", quant_dir)
    quant_dir.mkdir(parents=True, exist_ok=True)

    manifest = read_manifest(manifest_path)
    sidecar = json.loads(sidecar_path.read_text()) if sidecar_path.is_file() else {"fovs": {}}

    # `discover_fovs` is the one place that knows how a sidecar is named next to its
    # TIFF, so the stage z positions come through it rather than a second guess here.
    raw_root = Path(args.raw_root) if args.raw_root else base / "raw"
    metadata_paths: dict[str, Path | None] = {}
    if raw_root.is_dir():
        for found in discover_fovs(raw_root):
            metadata_paths[fov_key(found)] = found.get("metadata_path")
    else:
        logger.warning("raw root %s not found; z ranges will be blank", raw_root)
    masks_dir = Path(args.masks) if args.masks else None
    prefix = f"perturb_{args.perturb_notochord}_" if args.perturb_notochord else ""

    rows: list[dict[str, Any]] = []
    artefacts: dict[str, dict[str, Path]] = {}
    perturbation_description: str | None = None

    for record in manifest:
        key = fov_key(record)
        if args.fov and key not in args.fov:
            continue
        entry = sidecar.get("fovs", {}).get(key, {})
        path = Path(record["path"])
        logger.info("measuring %s", key)

        channels = classify_channels((record.get("channel_names") or "").split("|"))
        bf_index = int(record.get("bf_channel_index") or channels.get("bf_index") or 0)
        gfp_index = int(record.get("gfp_channel_index") or channels.get("gfp_index") or 1)

        bf_proj = read_projections(path, bf_index, args.matched_planes)
        gfp_proj = read_projections(path, gfp_index, args.matched_planes)

        z_by_plane = plane_z_positions(metadata_paths.get(key))
        axial_by_set = {
            "matched11": z_range(z_by_plane, range(gfp_proj["matched_planes"])),
            "all": z_range(z_by_plane, range(gfp_proj["n_planes"])),
        }
        shape = bf_proj[("matched11", "mean")].shape

        # Segment on the primary plane set, then reuse that mask for every plane
        # set, so the only thing changing between rows is the pixels averaged.
        bf_ds = downsample(bf_proj[("matched11", "mean")], DOWNSAMPLE)
        regions_ds, diagnostics, geometry = build_regions(
            bf_ds, args.core_fraction)

        # Review only, and computed after segmentation is complete. See gfp_depth_profile.
        gfp_u = gfp_depth_profile(
            downsample(gfp_proj[("matched11", "mean")], DOWNSAMPLE),
            geometry["trunk"], geometry["relative_depth"])
        diagnostics["gfp_profile_review_only"] = gfp_u

        if args.perturb_notochord:
            regions_ds, diagnostics, _, perturbation_description = perturb_regions(
                bf_ds, args.core_fraction, args.perturb_notochord)
            diagnostics["gfp_profile_review_only"] = gfp_u
            diagnostics["notes"].append(
                f"PERTURBATION APPLIED: {perturbation_description}. Not a measurement of anatomy.")

        mask_source = "auto"
        regions_full = upsample_mask(regions_ds, DOWNSAMPLE, shape)
        if masks_dir is not None:
            loaded = load_masks(masks_dir, fov_slug(record), shape)
            if loaded is not None:
                regions_full = loaded
                # The directory NAME only. A full path -- /tmp or otherwise -- must not
                # reach a deliverable column; the run's JSON sidecar carries it instead.
                if args.mask_provenance == "human":
                    mask_source = f"human:{args.reviewed_by}"
                else:
                    mask_source = f"external:{masks_dir.name}"
                logger.info("  using masks from %s (provenance %s)",
                            masks_dir, args.mask_provenance)
            else:
                logger.warning("  no corrected mask for %s in %s; using the auto proposal",
                               fov_slug(record), masks_dir)

        # The mask-validity gate runs on the primary projection and the final mask,
        # whether that mask is the auto proposal or a supplied one.
        validity = mask_validity(gfp_proj[(PRIMARY_PLANE_SET, PRIMARY_PROJECTION)], regions_full)
        diagnostics["mask_validity"] = validity
        if validity.get("evaluated") and not validity["passed"]:
            for reason in validity["reasons"]:
                diagnostics["notes"].append("MASK-VALIDITY GATE FAILED: " + reason)

        confidence = grade_confidence(diagnostics, mask_source)

        for plane_set in ("matched11", "all"):
            for projection in ("mean", "max"):
                for model in ("plane", "scalar"):
                    gfp = measure_channel(gfp_proj[(plane_set, projection)], regions_full,
                                          subtract=True, model=model)
                    bf = measure_channel(bf_proj[(plane_set, projection)], regions_full,
                                         subtract=False, model=model)
                    rows.append(build_row(
                        record, mask_source, plane_set,
                        gfp_proj["matched_planes"] if plane_set == "matched11" else gfp_proj["n_planes"],
                        gfp_proj["n_planes"], projection, model, gfp, bf,
                        diagnostics, gfp_u, confidence, axial_by_set[plane_set], validity,
                    ))

        written = write_masks(quant_dir, fov_slug(record), regions_full,
                             bf_proj[("matched11", "mean")], entry, diagnostics, prefix)
        if not args.no_overlays:
            written["overlay"] = render_proposal(
                quant_dir, record, regions_full, bf_proj[("matched11", "mean")],
                gfp_proj[("matched11", "mean")], entry, diagnostics, mask_source, prefix,
            )
        artefacts[key] = written

    if not rows:
        logger.error("no field of view matched; nothing measured")
        return 1

    out_name = args.out_name
    if is_selftest and not out_name.startswith("selftest_"):
        out_name = f"selftest_{out_name}"
    csv_path = guarded_path(quant_dir, out_name)
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    cross_view = cross_view_area_check(rows)
    for row in rows:
        extra = cross_view.get(f"{row['arm']}/{row['embryo']}/{row['position']}", [])
        for message in extra:
            marker = "CROSS-VIEW INSTABILITY: " + message
            if marker not in row["flags"]:
                row["flags"] = f"{row['flags']} | {marker}" if row["flags"] else marker

    gate = evaluate_gate(rows)
    gate_path = guarded_path(quant_dir, f"{prefix}assay_gate.json")
    gate_path.write_text(json.dumps(gate, indent=2) + "\n")

    sensitivity = None
    if args.perturb_notochord:
        sensitivity = sensitivity_verdict(
            rows, quant_dir.parent / "measurements.csv", args.perturb_notochord)

    print_report(rows, gate, artefacts, csv_path, perturbation_description, sensitivity)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
