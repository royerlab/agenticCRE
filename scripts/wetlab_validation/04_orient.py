#!/usr/bin/env python3
"""Stage 4: propose the transform that puts each embryo head-left, tail-right, dorsal-up.

The script segments the embryo from brightfield, proposes an orientation, and
writes the proposal to a sidecar. It never rewrites the source pixels, and it
never writes into the raw tree.

Why a recorded transform instead of re-saved pixels
---------------------------------------------------
`rot90` and the two flips are lossless: they permute pixels and change no
value. An arbitrary-angle rotation interpolates, so it invents values that were
never measured. The proposal therefore splits in two:

    rot90_k, flip_lr, flip_ud   lossless, safe for quantification
    fine_angle_deg              display only, NEVER applied to pixels that
                                feed a measurement

A recorded transform is also reviewable and overridable. Rewritten pixels are
neither: once the array is resaved, a wrong call is invisible.

How the proposal is made
------------------------
Segmentation runs on the per-z median of the brightfield channel, downsampled.
The embryo is the largest connected component of `|projection - median|` after
an Otsu threshold. The median projection is deliberate: in one FOV the first z
plane is focused on the dish, not the embryo, and a mean or a best-focus plane
picks up that debris.

`regionprops` orientation is reported but NOT used. A 24 hpf embryo curls
around its yolk, so the mask is nearly as wide as it is tall -- eccentricity
0.64 on one FOV here -- and the major-axis angle of a curled blob does not
track the head-tail axis. The axis comes instead from the two geodesic tips of
the mask: the mask point farthest from an arbitrary seed, then the point
farthest from that. Those are the two ends of the body however much it curves.

Two independent cues then name the anterior tip, and the sidecar records both
plus whether they agree:

    thickness       the head end is thicker; compare the median local width
                    (2 x distance transform) within a band of each tip
    yolk proximity  the yolk sits at the anterior-ventral pole, so the tip
                    nearer the yolk is anterior

Dorsal is the side the body arc bows toward. Measuring that needs care: the
yolk is part of the mask, so a geodesic path from head to tail cuts straight
through it and follows no anatomy. The script excises the yolk disk first, so
the path is forced along the body, and then takes the signed perpendicular
deviation of that path from the head-tail chord. The yolk is ventral, the body
wraps dorsal to it, so the deviation points dorsal.

Every proposal is a proposal. The thickness cue separated the two ends by only
10% on the tbxta FOVs, and one FOV has its yolk clipped by the frame edge,
which moves the inscribed circle off the yolk. Confidence is recorded per FOV
and the thumbnails exist so a human can confirm or override in seconds.

Overriding a FOV
----------------
Two paths, no code edit needed:

    1. Edit the sidecar. Set the transform fields by hand and set
       `"source": "human_override"`. Later runs preserve any entry whose
       source is an override and recompute the rest. `--force-recompute`
       overrules that.

    2. `--set`, which edits the sidecar for you:

           python 04_orient.py --set 'tbxta/embryo3/Pos0:rot90_k=1,flip_ud=true'

       The key is `arm/embryo/position`; a unique suffix such as `Pos0` also
       resolves. Allowed fields: rot90_k, flip_lr, flip_ud, fine_angle_deg,
       review, reviewed_by, human_confirmed, notes. Put `notes=` last: it is
       free prose, so it consumes the rest of the directive and may contain
       commas.

       Changing a transform field pins the entry against recomputation.
       Annotating without changing a transform leaves the heuristics live, so a
       later fix to the code still reaches it. Thumbnails redraw on the next
       plain run, including for overridden FOVs, so a correction is checked the
       same way as a proposal.

Who checked what
----------------
`review` is a controlled vocabulary and the distinction in it is the point:

    unreviewed              nobody has looked
    agent_vision_checked    an agent read the rendered thumbnail and agreed.
                            A real check, and not a person.
    confirmed               a named human signed off

`reviewed_by` names whoever it was. `human_confirmed` is a separate boolean and
is the only field that claims a person was involved; nothing in this script sets
it True, and `--set` refuses `review=confirmed` or `human_confirmed=true`
without a `reviewed_by` that is not an agent. A human signs off with:

    python 04_orient.py --set 'Pos0:human_confirmed=true,review=confirmed,reviewed_by=<name>'

This matters most on the dorsoventral axis, which is the weakest thing this
script produces. Labelling an agent's own look at its own output as human review
is how a coin-flip orientation call reaches a published figure.

Usage:
    python scripts/wetlab_validation/04_orient.py
    python scripts/wetlab_validation/04_orient.py --selftest
    python scripts/wetlab_validation/04_orient.py --no-thumbnails
    python scripts/wetlab_validation/04_orient.py --set 'Pos0:flip_lr=true'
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
from matplotlib.patches import Circle
from scipy import ndimage as ndi
from skimage.filters import gaussian, threshold_otsu
from skimage.graph import MCP_Geometric
from skimage.measure import label, regionprops
from skimage.morphology import disk, remove_small_holes, remove_small_objects


def _load_io_helpers() -> Any:
    """Import the sibling `_io.py` by file path.

    `import _io` cannot reach that file. `_io` is a CPython builtin -- the C
    accelerator behind the stdlib `io` -- and builtin modules outrank every
    `sys.path` entry, so a plain import silently returns the stdlib module and
    then fails on the first name it does not have.
    """
    module_path = Path(__file__).resolve().parent / "_io.py"
    spec = importlib.util.spec_from_file_location("wetlab_validation_io", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the shared IO helpers from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_io = _load_io_helpers()
classify_channels = _io.classify_channels
discover_fovs = _io.discover_fovs
parse_mm_metadata = _io.parse_mm_metadata
probe_ome_tiff = _io.probe_ome_tiff

logger = logging.getLogger("wetlab_validation.orient")

DEFAULT_BASE = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
SIDECAR_NAME = "orientation.json"
DOWNSAMPLE = 4  # segmentation runs on every 4th pixel; ~0.5 s per FOV

OVERRIDE_FIELDS = {
    "rot90_k": int,
    "flip_lr": bool,
    "flip_ud": bool,
    "fine_angle_deg": float,
    "review": str,
    "reviewed_by": str,
    "human_confirmed": bool,
    "clear_notes": bool,
    "notes": str,
}

# Provenance vocabulary. An agent looking at its own thumbnail is a real check and
# worth recording, but it is not a person signing off, and the two must not share
# a label: a future reader who sees "confirmed" on a dorsal call graded LOW will
# assume someone with a microscope agreed. `human_confirmed` is the only field
# that claims that, `--set` refuses to set it without a named reviewer, and
# nothing in this script ever sets it True on its own.
REVIEW_UNREVIEWED = "unreviewed"
REVIEW_AGENT = "agent_vision_checked"
REVIEW_HUMAN = "confirmed"
REVIEW_STALE = "stale-agent-check-transform-changed"
REVIEW_VALUES = (REVIEW_UNREVIEWED, REVIEW_AGENT, REVIEW_HUMAN, REVIEW_STALE)

SOURCE_AUTO = "auto"
SOURCE_AGENT_OVERRIDE = "agent_override"
SOURCE_HUMAN_OVERRIDE = "human_override"
OVERRIDE_SOURCES = (SOURCE_AGENT_OVERRIDE, SOURCE_HUMAN_OVERRIDE)

# Batch-level observations, recorded once in the sidecar rather than per FOV.
BATCH_CAVEATS = [
    "OBSERVATION, not a measurement: the randomseed embryo looks more developed "
    "than the tbxta pair -- more elongated body, more distinct somites, a clearly "
    "visible eye, a straighter tail, against a curled tbxta with no obvious eye. "
    "If the arms sit at different stages then notochord size and expression timing "
    "differ, which weakens any cross-arm comparison on its own, separately from the "
    "exposure and z-depth confounds. No developmental stage has been estimated and "
    "none should be inferred from this note; it records morphology only.",
    "No negative control in this batch, so there is no measured GFP floor. Nothing "
    "absolute can be said about randomseed GFP -- only how it appears next to the "
    "positive control under an identical display range.",
]


# --------------------------------------------------------------------------
# The transform: lossless part, its inverse, and the point mapping
# --------------------------------------------------------------------------


def apply_lossless(array: np.ndarray, rot90_k: int, flip_lr: bool, flip_ud: bool) -> np.ndarray:
    """Apply the lossless part of a transform to the last two axes.

    Order is rotate, then left-right flip, then up-down flip. `apply_inverse`
    undoes exactly this order. Every step is a pure permutation of pixels, so
    no value changes.
    """
    out = np.rot90(array, k=rot90_k, axes=(-2, -1))
    if flip_lr:
        out = np.flip(out, axis=-1)
    if flip_ud:
        out = np.flip(out, axis=-2)
    return out


def apply_inverse(array: np.ndarray, rot90_k: int, flip_lr: bool, flip_ud: bool) -> np.ndarray:
    """Invert `apply_lossless`. The flips are involutions, so only the order matters."""
    out = array
    if flip_ud:
        out = np.flip(out, axis=-2)
    if flip_lr:
        out = np.flip(out, axis=-1)
    return np.rot90(out, k=-rot90_k, axes=(-2, -1))


def transform_point(
    point_yx: tuple[float, float],
    shape: tuple[int, int],
    rot90_k: int,
    flip_lr: bool,
    flip_ud: bool,
) -> tuple[float, float]:
    """Map one (row, col) through the same transform `apply_lossless` applies.

    `np.rot90` reads new[i, j] from old[j, W - 1 - i], so one counter-clockwise
    step sends (y, x) to (W - 1 - x, y) and the shape swaps. Keeping this in
    lockstep with `apply_lossless` is what lets the caller verify a proposal by
    transforming landmarks instead of reasoning about signs. `test_point_map`
    checks the two against each other on real arrays.
    """
    y, x = float(point_yx[0]), float(point_yx[1])
    height, width = shape
    for _ in range(rot90_k % 4):
        y, x = (width - 1 - x), y
        height, width = width, height
    if flip_lr:
        x = width - 1 - x
    if flip_ud:
        y = height - 1 - y
    return y, x


def transformed_shape(shape: tuple[int, int], rot90_k: int) -> tuple[int, int]:
    return (shape[1], shape[0]) if rot90_k % 2 else (shape[0], shape[1])


# --------------------------------------------------------------------------
# Reading pixels
# --------------------------------------------------------------------------


def read_channel_downsampled(path: Path, channel: int, step: int) -> np.ndarray:
    """Read one channel of a ZCYX OME-TIFF plane by plane, downsampling each plane.

    `_multifile=False` is required. Without it a multi-file OME series pulls in
    the sibling stage positions and the returned array is the wrong embryo.

    Reading plane by plane through the tifffile zarr view keeps peak memory at
    one plane (~10 MB) instead of a whole 160 MB field of view.
    """
    with tifffile.TiffFile(path, _multifile=False) as handle:
        series = handle.series[0]
        axes = series.axes
        store = zarr.open(series.aszarr(), mode="r")
        if axes == "ZCYX":
            planes = [np.asarray(store[i, channel])[::step, ::step] for i in range(store.shape[0])]
        elif axes == "CYX":
            planes = [np.asarray(store[channel])[::step, ::step]]
        elif axes == "CZYX":
            planes = [np.asarray(store[channel, i])[::step, ::step] for i in range(store.shape[1])]
        else:
            raise ValueError(f"unsupported axis order {axes!r} in {path.name}; extend this reader")
    return np.stack(planes).astype(np.float32)


# --------------------------------------------------------------------------
# Segmentation
# --------------------------------------------------------------------------


def segment_embryo(projection: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Return the embryo mask and any notes raised while finding it.

    The embryo is whatever deviates most from the background level, in either
    direction: a brightfield embryo is darker than the field in places and
    brighter in others, so thresholding the raw intensity splits it in half.
    Thresholding `|projection - median|` keeps it whole.

    KNOWN DEFECT, confirmed and not fixed here
    ------------------------------------------
    This loses the yolk interior on tbxta/embryo3/Pos0. That yolk images as
    bright granular tissue sitting near the field median, so the deviation test
    fails across it, and the yolk arrives as a notch open to the frame edge which
    `binary_fill_holes` cannot close. A 40-px disk at the hand-located yolk
    centre is 0% inside the returned mask. Reported by the quantify stage and
    reproduced here.

    How much it costs depends on the projection the caller passes in: the mask
    covers 11.3% of that frame from a mean projection and 14.7% from the median
    projection this pipeline uses, against 19.0% expected from the stitched mask.
    So the median projection recovers about a third of the loss and roughly 23%
    of the in-frame embryo is still missing. The sibling FOV is fine -- Pos1
    measures 23.5% against 74531/73636 predicted, within 1.2%.

    Why it is not fixed: a convex-hull envelope with texture add-back does seal
    that yolk (77% of the disk recovered, mask 18.1% against the 19.0% target)
    but inflates randomseed/embryo1/Pos0 from 24.5% to 31.7% of the frame,
    heading for the 37% at which the quantify stage measured mounting debris
    merging into the embryo. Closing-based envelopes at radius 20 and 40 -- the
    approach `06_quantify.embryo_region` uses -- leave the yolk at 0% on a median
    projection. No setting fixed one FOV without degrading the other, so this
    stage keeps the tight, debris-free boundary that axis-finding wants, and
    records the loss instead of trading it for a worse one.

    Nothing here depends on the difference: the proposed transform is identical
    under either mask on all three FOVs. `find_yolk` does depend on it, and says
    so.

    `06_quantify.embryo_region` seals the yolk and should, because its background
    region has to exclude the autofluorescing yolk. Two definitions, different
    jobs, both documented.
    """
    notes: list[str] = []
    deviation = gaussian(np.abs(projection - float(np.median(projection))), sigma=3)
    mask = deviation > threshold_otsu(deviation)
    mask = remove_small_objects(mask, 500)
    mask = ndi.binary_closing(mask, structure=disk(9))
    mask = remove_small_holes(mask, 200_000)

    labels = label(mask)
    if labels.max() == 0:
        raise ValueError("segmentation found no object above the Otsu threshold")

    components = sorted(regionprops(labels), key=lambda p: -p.area)
    mask = ndi.binary_fill_holes(labels == components[0].label)

    if len(components) > 1:
        ratio = components[1].area / components[0].area
        if ratio > 0.2:
            notes.append(
                f"second object is {ratio:.0%} of the embryo area; debris or a neighbouring embryo "
                "may have been picked instead -- check the thumbnail"
            )

    area_fraction = mask.sum() / mask.size
    if area_fraction < 0.02:
        notes.append(f"mask covers only {area_fraction:.1%} of the frame; suspiciously small")
    if area_fraction > 0.6:
        notes.append(f"mask covers {area_fraction:.0%} of the frame; the threshold probably caught the background")

    return mask, notes


def frame_edge_contact(mask: np.ndarray, margin_fraction: float = 0.02) -> dict[str, Any]:
    """Report which frame edges the mask touches, or comes within a margin of.

    A clipped embryo is not a segmentation problem -- it is a QC finding. It
    also skews the yolk detector, because the inscribed circle of a truncated
    sphere is smaller than the sphere.
    """
    height, width = mask.shape
    margin_y = max(1, int(round(margin_fraction * height)))
    margin_x = max(1, int(round(margin_fraction * width)))
    rows = np.nonzero(mask.any(axis=1))[0]
    cols = np.nonzero(mask.any(axis=0))[0]
    gaps = {
        "top": int(rows[0]),
        "bottom": int(height - 1 - rows[-1]),
        "left": int(cols[0]),
        "right": int(width - 1 - cols[-1]),
    }
    touching = [edge for edge, gap in gaps.items() if gap == 0]
    near = [
        edge
        for edge, gap in gaps.items()
        if gap > 0 and gap <= (margin_y if edge in ("top", "bottom") else margin_x)
    ]
    return {"gap_px_downsampled": gaps, "touching": touching, "near": near}


def find_yolk(mask: np.ndarray, edge_report: dict[str, Any]) -> dict[str, Any]:
    """Return the largest disk that fits inside the mask. This is NOT the yolk.

    The name is kept because callers use it as a yolk proxy, but read the
    limitation before trusting the centre.

    On tbxta/embryo3/Pos0 this function returns centre (380, 331) radius 57,
    which sits on trunk tissue while the yolk is around (475, 250) -- roughly two
    radii away. The disk is well inside the frame, so no frame-based test catches
    it.

    An earlier version of this docstring blamed the premise: that the yolk is the
    thickest part of the embryo, which fails for a curled embryo where the trunk
    overlies the yolk in projection. That was wrong, and the real cause is
    upstream. `segment_embryo` never puts that yolk in the mask at all, because
    the yolk images as bright granular tissue near the field median and the
    `|projection - median|` test fails across it. Measured: a 40-px disk at the
    hand-located yolk centre is **0%** inside the mask, while the same disk at
    this function's returned centre is 100% inside it. With no mask over the
    yolk, the distance transform there is zero, so the maximum has nowhere to go
    but the trunk. See `segment_embryo` for why that is not fixed here.

    So the premise is sound and the input is not. On a mask with the yolk sealed
    the disk lands on the yolk sphere.

    What the returned flags do and do not mean:

        not_truncated_by_frame  the disk does not reach the frame boundary.
                                That is all it tests. An earlier version called
                                this `reliable`, which claimed far more than it
                                checked.
        placement_verified      always False. Nothing here confirms the disk is
                                on the yolk. Intensity and circularity tests were
                                tried on this data and were not dependable, so
                                no such test is claimed.

    Consequence for callers: `call_dorsal` projects from this centre, so on any
    FOV where placement is unverified its projection is not a measurement and
    must not be reported as one. `call_anterior` uses only the *relative*
    distance from each tip to this centre, which is far more forgiving -- on
    tbxta/Pos0 the corrected yolk centre gives tip distances 125 against 344, a
    ratio of 2.76 rather than 1.40, so the anterior call is unchanged and its
    margin is wider than recorded.

    Where the mask runs off the frame the distance transform is measured against
    the frame edge, which shrinks a clipped disk. Replicating the mask across
    that edge before the transform removes the artificial boundary.
    """
    pad = max(mask.shape) // 4
    padded = np.pad(mask, pad, mode="edge")
    distance = ndi.distance_transform_edt(padded)[pad:-pad, pad:-pad]
    distance = np.where(mask, distance, 0.0)
    centre = np.unravel_index(int(np.argmax(distance)), distance.shape)
    radius = float(distance[centre])

    # Frame truncation only. A tail tip that runs off the top of the frame says
    # nothing about a disk sitting in the middle, and a disk in the middle sitting
    # on the wrong structure is invisible to this test.
    height, width = mask.shape
    overhang = max(
        radius - centre[0],
        radius - centre[1],
        radius - (height - 1 - centre[0]),
        radius - (width - 1 - centre[1]),
    )
    truncated = overhang > -0.05 * radius
    return {
        "centre_yx": (int(centre[0]), int(centre[1])),
        "radius_px": radius,
        "not_truncated_by_frame": not truncated,
        "placement_verified": False,
        "yolk_overhang_px": float(overhang),
        "note": (
            f"the disk reaches the frame boundary (overhang {overhang:+.0f} px), so it is "
            "truncated and its centre is a guess"
            if truncated
            else ""
        ),
        "placement_note": (
            "the disk is the thickest point of the mask, which in a curled embryo is where the "
            "trunk overlies the yolk rather than the yolk itself. Placement on the yolk is NOT "
            "tested. Measured off by more than a radius on tbxta/embryo3/Pos0."
        ),
    }


# --------------------------------------------------------------------------
# Axis, anterior end, dorsal side
# --------------------------------------------------------------------------


def _geodesic(mask: np.ndarray, start: tuple[int, int]) -> tuple[np.ndarray, MCP_Geometric]:
    mcp = MCP_Geometric(np.where(mask, 1.0, np.inf), fully_connected=True)
    costs, _ = mcp.find_costs([start])
    return np.where(mask, costs, np.inf), mcp


def _farthest(costs: np.ndarray) -> tuple[int, int]:
    finite = np.where(np.isfinite(costs), costs, -1.0)
    index = np.unravel_index(int(np.argmax(finite)), costs.shape)
    return int(index[0]), int(index[1])


def find_tips(mask: np.ndarray) -> dict[str, Any]:
    """Return the two ends of the body as geodesic extrema of the mask.

    Two passes of the standard double-sweep: farthest point from an arbitrary
    seed, then farthest point from that. Distances run inside the mask, so a
    body curled through 180 degrees still yields its two real ends -- which a
    straight-line moment of inertia does not.
    """
    rows, cols = np.nonzero(mask)
    seed_costs, _ = _geodesic(mask, (int(rows[0]), int(cols[0])))
    first = _farthest(seed_costs)
    costs_a, _ = _geodesic(mask, first)
    second = _farthest(costs_a)
    costs_b, _ = _geodesic(mask, second)
    return {
        "tip_a": first,
        "tip_b": second,
        "costs_a": costs_a,
        "costs_b": costs_b,
        "geodesic_diameter": float(costs_a[second]),
    }


def call_anterior(
    mask: np.ndarray, tips: dict[str, Any], yolk: dict[str, Any]
) -> dict[str, Any]:
    """Decide which tip is the head, from two independent cues, and say if they agree.

    Cue 1, thickness: the head end is thicker than the tail end. Measured as the
    median local width within a geodesic band around each tip, so the value
    describes the end region rather than the single tip pixel.

    Cue 2, yolk proximity: the yolk sits at the anterior-ventral pole, so the
    tip nearer the yolk centre is anterior.

    Neither cue is decisive on its own. The separation the thickness cue found
    on the two tbxta FOVs here was 11-12%, which is inside anything I would
    call noise. Agreement between the two cues is the signal worth reporting,
    and it is what sets the confidence field.

    When the cues disagree the more decisive one wins, measured as how far its
    ratio sits above 1. That is a heuristic, and the two ratios are not on a
    common scale, so a disagreement always lands the FOV at low confidence with
    a note asking for a human call. On the one FOV here where the cues
    disagreed, thickness separated the ends by 1.12 and yolk proximity by 1.40;
    the margin rule picks yolk proximity, which the thumbnail confirms is the
    correct end.
    """
    tip_a, tip_b = tips["tip_a"], tips["tip_b"]
    width_map = 2.0 * ndi.distance_transform_edt(mask)
    band = 0.15 * tips["geodesic_diameter"]

    def end_thickness(costs: np.ndarray) -> float:
        selection = mask & np.isfinite(costs) & (costs < band)
        if not selection.any():
            return float("nan")
        return float(np.median(width_map[selection]))

    thickness_a = end_thickness(tips["costs_a"])
    thickness_b = end_thickness(tips["costs_b"])
    thick_head = tip_a if thickness_a >= thickness_b else tip_b
    thick_ratio = float(max(thickness_a, thickness_b) / min(thickness_a, thickness_b))

    centre = np.array(yolk["centre_yx"], dtype=float)
    distance_a = float(np.linalg.norm(np.array(tip_a, dtype=float) - centre))
    distance_b = float(np.linalg.norm(np.array(tip_b, dtype=float) - centre))
    near_head = tip_a if distance_a <= distance_b else tip_b
    near_ratio = float(max(distance_a, distance_b) / max(min(distance_a, distance_b), 1e-6))

    agree = thick_head == near_head
    if agree:
        head = thick_head
        decided_by = "both cues agree"
    elif near_ratio - 1.0 >= thick_ratio - 1.0:
        head = near_head
        decided_by = (
            f"yolk proximity, the wider margin ({near_ratio:.2f} against {thick_ratio:.2f}); "
            "cues disagreed"
        )
    else:
        head = thick_head
        decided_by = (
            f"thickness, the wider margin ({thick_ratio:.2f} against {near_ratio:.2f}); "
            "cues disagreed"
        )
    tail = tip_b if head == tip_a else tip_a

    return {
        "head_yx": head,
        "tail_yx": tail,
        "cue_thickness": {
            "thickness_a": thickness_a,
            "thickness_b": thickness_b,
            "ratio": thick_ratio,
            "picks": "tip_a" if thick_head == tip_a else "tip_b",
        },
        "cue_yolk_proximity": {
            "distance_a": distance_a,
            "distance_b": distance_b,
            "ratio": near_ratio,
            "picks": "tip_a" if near_head == tip_a else "tip_b",
            "disk_not_truncated_by_frame": yolk["not_truncated_by_frame"],
            "disk_placement_verified": yolk["placement_verified"],
        },
        "cues_agree": agree,
        "decided_by": decided_by,
    }


def call_dorsal(
    mask: np.ndarray,
    head: tuple[int, int],
    tail: tuple[int, int],
    yolk: dict[str, Any],
    geodesic_diameter: float,
) -> dict[str, Any]:
    """Propose the dorsal direction as a unit vector in (row, col), plus its evidence.

    Read the caveat before trusting the output. On the three FOVs in this batch
    this heuristic is right on one of the two I could verify, and its own
    alignment statistic is below the useful threshold on all three. Treat the
    dorsal field as a suggestion to be confirmed from the thumbnail, not as a
    measurement. The anterior-posterior call is much stronger; the two are
    graded separately for that reason.

    What the heuristic does: the yolk is ventral and the trunk lies dorsal to
    it, so the vector from the yolk centre to the trunk centroid should point
    dorsally. The trunk is the mask minus the yolk disk minus a disk at each
    tip, so the head lobe and the distal tail do not drag the centroid along
    the body axis. That vector is then projected onto the axis perpendicular to
    the head-tail chord to give a sign.

    `alignment` is `|v_hat . n_hat|`: how much of the yolk-to-trunk vector lies
    across the body rather than along it. Near 1 the vector genuinely measures
    dorsoventral position. Near 0 it points along the head-tail axis, the
    projection is a residual, and its sign is noise. All three FOVs here land
    at 0.15 to 0.49, so all three are reported as not confident.

    Four other approaches were tried and each failed on real data, which is
    why the code does not use them:

        Mask centroid against the chord. The yolk straddles the chord on a
        curled embryo, so the offset is meaningless.

        Bow of the geodesic midline. The yolk belongs to the mask, so the path
        takes the shortcut straight through it and traces no anatomy.

        Thickness-weighted path around an excised yolk. What remains is a closed
        ring, because the mask includes a thin ventral rim on the far side of
        the yolk, and any excision wide enough to cut that rim also severs the
        trunk. The path went ventral on both tbxta FOVs.

        Tissue depth beyond the yolk in perpendicular wedges. The yolk disk
        comes from the largest inscribed circle, which grows past the yolk
        wherever the trunk overlies it in projection, so the disk is oversized
        and shifted toward the trunk. That inverted the measurement on one FOV.

    The common thread: on an embryo curled through 180 degrees the axis
    perpendicular to the head-tail chord is a poor stand-in for the
    dorsoventral axis, and every proxy built on it inherits that error.
    Resolving this properly needs a real anatomical landmark -- somite
    periodicity, or the eyes -- which is more machinery than a proposal step
    warrants when a human confirms each FOV anyway.
    """
    head_v = np.array(head, dtype=float)
    tail_v = np.array(tail, dtype=float)
    axis = tail_v - head_v
    axis_length = float(np.linalg.norm(axis))
    if axis_length < 1e-6:
        raise ValueError("head and tail coincide; cannot define an axis")
    unit = axis / axis_length
    normal = np.array([-unit[1], unit[0]])  # rotate 90 deg in (row, col)

    centre = np.array(yolk["centre_yx"], dtype=float)
    radius = max(yolk["radius_px"], 1.0)
    tip_radius = 0.22 * geodesic_diameter

    grid_y, grid_x = np.ogrid[: mask.shape[0], : mask.shape[1]]

    def disk_at(point: np.ndarray, disk_radius: float) -> np.ndarray:
        return (grid_y - point[0]) ** 2 + (grid_x - point[1]) ** 2 <= disk_radius**2

    trunk = mask & ~disk_at(centre, radius) & ~disk_at(head_v, tip_radius) & ~disk_at(tail_v, tip_radius)
    trunk = ndi.binary_opening(trunk, structure=np.ones((3, 3)))

    if trunk.sum() >= 50:
        vector = np.array(ndi.center_of_mass(trunk)) - centre
        norm = float(np.linalg.norm(vector))
        projection = float(vector @ normal)
        alignment = abs(projection) / norm if norm > 0 else 0.0
        direction = normal * (1.0 if projection >= 0 else -1.0)
        # The projection is measured FROM the disk centre, so if the disk is not
        # verified to sit on the yolk the number describes nothing physical. It is
        # withheld rather than printed, because a figure that shows "0.49" invites
        # a reader to treat it as a measurement. The direction is still returned,
        # as a proposal, and the axis is graded LOW.
        placed = yolk["not_truncated_by_frame"] and yolk["placement_verified"]
        return {
            "dorsal_unit_yx": (float(direction[0]), float(direction[1])),
            "method": (
                "disk centre to trunk centroid, projected across the head-tail axis"
                + ("" if placed else " -- NOT a measurement: the disk is not verified to sit "
                                    "on the yolk, so the numbers below describe an unplaced disk")
            ),
            "trunk_area_px": int(trunk.sum()),
            "projection_px": round(projection, 1) if placed else None,
            "alignment": round(float(alignment), 2) if placed else None,
            "projection_px_unplaced": round(projection, 1),
            "alignment_unplaced": round(float(alignment), 2),
            "confident": bool(alignment > 0.5 and placed),
        }

    centroid = np.array(ndi.center_of_mass(mask), dtype=float)
    offset = float((centroid - head_v) @ normal)
    direction = -normal * np.sign(offset) if offset != 0 else normal
    return {
        "dorsal_unit_yx": (float(direction[0]), float(direction[1])),
        "method": "fallback: opposite the mask centroid, which the yolk dominates",
        "trunk_area_px": int(trunk.sum()),
        "projection_px": None,
        "alignment": None,
        "projection_px_unplaced": round(offset, 1),
        "alignment_unplaced": 0.0,
        "confident": False,
    }


# --------------------------------------------------------------------------
# Turning the landmarks into a transform
# --------------------------------------------------------------------------


def propose_transform(
    shape: tuple[int, int],
    head: tuple[int, int],
    tail: tuple[int, int],
    dorsal_unit_yx: tuple[float, float],
) -> dict[str, Any]:
    """Choose rot90_k / flip_ud / fine_angle so head goes left, tail right, dorsal up.

    The choice is not reasoned out from sign conventions -- it is searched and
    then checked. Every one of the eight lossless combinations is applied to the
    landmarks through `transform_point`, and the one that puts the head left of
    the tail and the dorsal vector upward wins, with the smallest residual
    rotation breaking ties. Getting a sign wrong here would silently mirror an
    embryo, and a search that verifies its own answer cannot make that mistake.

    `fine_angle_deg` is the residual that would bring the head-tail axis exactly
    horizontal. It is recorded, not applied: an arbitrary-angle rotation
    interpolates, so it must never touch pixels that feed a measurement.
    """
    head_v = np.array(head, dtype=float)
    tail_v = np.array(tail, dtype=float)
    dorsal_end = head_v + np.array(dorsal_unit_yx, dtype=float) * 100.0

    candidates = []
    for rot90_k in range(4):
        for flip_lr in (False, True):
            for flip_ud in (False, True):
                new_shape = transformed_shape(shape, rot90_k)
                t_head = transform_point(tuple(head_v), shape, rot90_k, flip_lr, flip_ud)
                t_tail = transform_point(tuple(tail_v), shape, rot90_k, flip_lr, flip_ud)
                t_dorsal = transform_point(tuple(dorsal_end), shape, rot90_k, flip_lr, flip_ud)

                axis = np.array([t_tail[1] - t_head[1], -(t_tail[0] - t_head[0])])  # x right, y up
                if axis[0] <= 0:
                    continue  # head must end up left of the tail
                if (t_dorsal[0] - t_head[0]) >= 0:
                    continue  # dorsal must end up toward smaller rows, i.e. up
                residual = float(np.degrees(np.arctan2(axis[1], axis[0])))
                candidates.append(
                    {
                        "rot90_k": rot90_k,
                        "flip_lr": flip_lr,
                        "flip_ud": flip_ud,
                        # Negative: this is the rotation still needed to level the axis.
                        "fine_angle_deg": -residual,
                        "residual_abs": abs(residual),
                        "n_flips": int(flip_lr) + int(flip_ud),
                        "shape_after": new_shape,
                    }
                )

    if not candidates:
        raise ValueError("no lossless combination satisfies head-left and dorsal-up")

    # rot90(k=3)+flip_ud and rot90(k=1)+flip_lr are the same transform, so both
    # survive the filter with the same residual. Prefer the flip_ud spelling:
    # a mirror across the horizontal axis is what a reader expects to see named.
    candidates.sort(key=lambda c: (c["residual_abs"], c["n_flips"], c["flip_lr"]))
    best = candidates[0]
    best.pop("residual_abs")
    return best


def grade_axes(anterior: dict[str, Any], dorsal: dict[str, Any], yolk: dict[str, Any]) -> dict[str, str]:
    """Grade the two axes separately, then combine.

    Keeping them apart matters: on this batch the anterior-posterior call is
    solid while the dorsoventral call is not, and a single combined grade would
    hide that. The combined grade is the weaker of the two, so a FOV whose
    dorsal side is a coin flip never reads as confirmed.
    """
    if anterior["cues_agree"] and anterior["cue_thickness"]["ratio"] >= 1.25:
        anterior_grade = "high"
    elif anterior["cues_agree"]:
        anterior_grade = "medium"
    else:
        anterior_grade = "low"

    dorsal_grade = "high" if dorsal["confident"] else "low"
    if not (yolk["not_truncated_by_frame"] and yolk["placement_verified"]) and dorsal_grade == "high":
        dorsal_grade = "medium"

    order = {"low": 0, "medium": 1, "high": 2}
    combined = min(anterior_grade, dorsal_grade, key=lambda g: order[g])
    return {
        "anterior_posterior": anterior_grade,
        "dorsal_ventral": dorsal_grade,
        "combined": combined,
    }


# --------------------------------------------------------------------------
# Per-FOV driver
# --------------------------------------------------------------------------


def orient_fov(row: dict[str, str], step: int = DOWNSAMPLE) -> dict[str, Any]:
    """Segment one FOV and return its sidecar entry."""
    path = Path(row["path"])
    bf_index = int(row["bf_channel_index"]) if row.get("bf_channel_index") not in (None, "") else 0

    stack = read_channel_downsampled(path, bf_index, step)
    projection = np.median(stack, axis=0)

    mask, notes = segment_embryo(projection)
    edges = frame_edge_contact(mask)
    if edges["touching"]:
        notes.append(f"embryo touches the frame edge(s): {', '.join(edges['touching'])}; it is clipped")
    if edges["near"]:
        gaps = {edge: edges["gap_px_downsampled"][edge] * step for edge in edges["near"]}
        notes.append(
            f"embryo comes within {gaps} full-resolution px of the frame edge; treat it as clipped"
        )

    yolk = find_yolk(mask, edges)
    if yolk["note"]:
        notes.append(yolk["note"])

    tips = find_tips(mask)
    anterior = call_anterior(mask, tips, yolk)
    dorsal = call_dorsal(
        mask, anterior["head_yx"], anterior["tail_yx"], yolk, tips["geodesic_diameter"]
    )
    grades = grade_axes(anterior, dorsal, yolk)
    transform = propose_transform(mask.shape, anterior["head_yx"], anterior["tail_yx"], dorsal["dorsal_unit_yx"])

    shape_props = regionprops(mask.astype(np.uint8))[0]
    if shape_props.eccentricity < 0.75:
        notes.append(
            f"mask eccentricity {shape_props.eccentricity:.2f}: the embryo is curled, so its "
            "major-axis angle is meaningless. The axis here comes from the geodesic tips instead."
        )
    if anterior["cue_thickness"]["ratio"] < 1.25:
        notes.append(
            f"head/tail thickness ratio is only {anterior['cue_thickness']['ratio']:.2f}; "
            "the thickness cue is weak on this FOV"
        )
    if not anterior["cues_agree"]:
        notes.append("the two anterior cues disagree; this FOV needs a human call")
    if not dorsal["confident"]:
        notes.append(
            f"dorsal is a weak proposal: yolk-to-trunk alignment with the dorsoventral axis is "
            f"{dorsal['alignment_unplaced']:.2f} (from an unplaced disk, so not a measurement), "
            "below the 0.5 threshold, so the sign is close to a coin "
            "flip. Confirm the dorsal side from the thumbnail before using this transform."
        )

    entry = {
        "arm": row["arm"],
        "embryo": row["embryo"],
        "position": row["position"],
        "path": str(path),
        "source": SOURCE_AUTO,
        "review": REVIEW_UNREVIEWED,
        "reviewed_by": None,
        "human_confirmed": False,
        "rot90_k": transform["rot90_k"],
        "flip_lr": transform["flip_lr"],
        "flip_ud": transform["flip_ud"],
        "fine_angle_deg": round(transform["fine_angle_deg"], 2),
        "confidence": grades["combined"],
        "confidence_per_axis": grades,
        "downsample": step,
        "mask_shape_yx": list(mask.shape),
        "landmarks_downsampled": {
            "head_yx": list(anterior["head_yx"]),
            "tail_yx": list(anterior["tail_yx"]),
            "yolk_centre_yx": list(yolk["centre_yx"]),
            "yolk_radius_px": round(yolk["radius_px"], 1),
            "geodesic_diameter_px": round(tips["geodesic_diameter"], 1),
        },
        "anterior_evidence": {
            "decided_by": anterior["decided_by"],
            "cues_agree": anterior["cues_agree"],
            "thickness": {
                k: (round(v, 2) if isinstance(v, float) else v)
                for k, v in anterior["cue_thickness"].items()
            },
            "yolk_proximity": {
                k: (round(v, 2) if isinstance(v, float) else v)
                for k, v in anterior["cue_yolk_proximity"].items()
            },
        },
        "dorsal_evidence": {
            "method": dorsal["method"],
            "trunk_area_px": dorsal["trunk_area_px"],
            "projection_px": dorsal["projection_px"],
            "alignment": dorsal["alignment"],
            "projection_px_unplaced": dorsal["projection_px_unplaced"],
            "alignment_unplaced": dorsal["alignment_unplaced"],
            "disk_placement_verified": yolk["placement_verified"],
            "confident": dorsal["confident"],
        },
        "regionprops_reference_only": {
            "orientation_deg": round(float(np.degrees(shape_props.orientation)), 1),
            "eccentricity": round(float(shape_props.eccentricity), 2),
            "axis_ratio": round(float(shape_props.axis_major_length / shape_props.axis_minor_length), 2),
        },
        "frame_edge": {
            "touching": edges["touching"],
            "near": edges["near"],
            "gap_full_res_px": {k: v * step for k, v in edges["gap_px_downsampled"].items()},
        },
        "notes": notes,
    }
    entry["_mask"] = mask
    entry["_projection"] = projection
    return entry


# --------------------------------------------------------------------------
# Thumbnails
# --------------------------------------------------------------------------


def _stretch(image: np.ndarray, low: float = 0.5, high: float = 99.5) -> np.ndarray:
    lo, hi = np.percentile(image, [low, high])
    if hi <= lo:
        return np.zeros_like(image, dtype=float)
    return np.clip((image - lo) / (hi - lo), 0.0, 1.0)


def write_thumbnail(entry: dict[str, Any], out_dir: Path) -> Path:
    """Write the review thumbnail: landmarks as found, then the proposed frame.

    The point of the figure is a decision that takes seconds. Left panel shows
    where the algorithm thinks the head, tail and yolk are, in the frame as
    acquired. Right panel shows the same field after the proposed lossless
    transform, with the anterior end and the dorsal side marked. If the head is
    not on the left of the right-hand panel, the proposal is wrong.
    """
    mask = entry["_mask"]
    projection = entry["_projection"]
    marks = entry["landmarks_downsampled"]
    head = tuple(marks["head_yx"])
    tail = tuple(marks["tail_yx"])
    yolk = tuple(marks["yolk_centre_yx"])
    k, flip_lr, flip_ud = entry["rot90_k"], entry["flip_lr"], entry["flip_ud"]

    grey = _stretch(projection)
    oriented = apply_lossless(grey, k, flip_lr, flip_ud)
    t_head = transform_point(head, grey.shape, k, flip_lr, flip_ud)
    t_tail = transform_point(tail, grey.shape, k, flip_lr, flip_ud)
    t_yolk = transform_point(yolk, grey.shape, k, flip_lr, flip_ud)

    label_text = f"{entry['arm']} / {entry['embryo']} / {entry['position']}"
    # Inch budget, as in 05_qc_render: the caption runs to five wrapped lines once
    # the provenance line and the unconfirmed-dorsal warning are both present, and
    # a fixed fraction let it collide with the panels.
    title_band, panel_band, caption_band = 0.75, 5.2, 1.35
    figure_height = title_band + panel_band + caption_band
    figure, axes = plt.subplots(1, 2, figsize=(13.5, figure_height), facecolor="white")

    axes[0].imshow(grey, cmap="gray", vmin=0, vmax=1)
    axes[0].contour(mask, [0.5], colors="#d62728", linewidths=1.2)
    axes[0].add_patch(Circle((yolk[1], yolk[0]), marks["yolk_radius_px"], fill=False, ec="#17becf", lw=2, ls="--"))
    axes[0].plot([head[1], tail[1]], [head[0], tail[0]], color="#ffcc00", lw=1.5)
    axes[0].plot(head[1], head[0], "o", ms=15, mfc="none", mec="#2ca02c", mew=3)
    axes[0].plot(tail[1], tail[0], "s", ms=15, mfc="none", mec="#ff7f0e", mew=3)
    axes[0].set_title(
        f"as acquired -- {label_text}\n"
        "circle = proposed ANTERIOR, square = POSTERIOR, dashed = yolk",
        fontsize=10,
    )

    axes[1].imshow(oriented, cmap="gray", vmin=0, vmax=1)
    axes[1].plot([t_head[1], t_tail[1]], [t_head[0], t_tail[0]], color="#ffcc00", lw=1.5)
    axes[1].plot(t_head[1], t_head[0], "o", ms=15, mfc="none", mec="#2ca02c", mew=3)
    axes[1].plot(t_tail[1], t_tail[0], "s", ms=15, mfc="none", mec="#ff7f0e", mew=3)
    axes[1].add_patch(Circle((t_yolk[1], t_yolk[0]), marks["yolk_radius_px"], fill=False, ec="#17becf", lw=2, ls="--"))
    height, width = oriented.shape
    axes[1].annotate(
        "", xy=(0.30 * width, 0.06 * height), xytext=(0.70 * width, 0.06 * height),
        arrowprops=dict(arrowstyle="-|>", lw=2.5, color="#2ca02c"),
    )
    axes[1].text(0.72 * width, 0.06 * height, "ANTERIOR", color="#2ca02c", fontsize=11,
                 fontweight="bold", va="center", ha="left")
    axes[1].annotate(
        "", xy=(0.06 * width, 0.10 * height), xytext=(0.06 * width, 0.34 * height),
        arrowprops=dict(arrowstyle="-|>", lw=2.5, color="#9467bd"),
    )
    axes[1].text(0.08 * width, 0.22 * height, "DORSAL", color="#9467bd", fontsize=11,
                 fontweight="bold", va="center", ha="left", rotation=90)
    grades = entry.get("confidence_per_axis", {})
    source = {
        SOURCE_HUMAN_OVERRIDE: "HUMAN OVERRIDE",
        SOURCE_AGENT_OVERRIDE: "AGENT OVERRIDE (no human review)",
    }.get(entry.get("source"), "auto proposal (no human review)")
    grade_text = (
        f"A-P {grades.get('anterior_posterior', '?').upper()}, D-V {grades.get('dorsal_ventral', '?').upper()}"
        if grades
        else f"confidence {entry['confidence'].upper()}"
    )
    axes[1].set_title(
        f"{source} -- rot90_k={k}, flip_lr={flip_lr}, flip_ud={flip_ud}\n"
        f"{grade_text}   (residual fine_angle {entry['fine_angle_deg']:+.1f} deg, NOT applied)",
        fontsize=10,
    )

    for axis in axes:
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_edgecolor("#333333")
            spine.set_linewidth(1.5)

    caption = (
        f"review: {entry.get('review', REVIEW_UNREVIEWED)} "
        f"(reviewed_by {entry.get('reviewed_by') or 'nobody'}, "
        f"human_confirmed {bool(entry.get('human_confirmed'))})   |   "
        f"anterior: {entry['anterior_evidence']['decided_by']}"
    )
    if grades.get("dorsal_ventral") == "low":
        caption += (
            "\nDORSAL SIDE UNCONFIRMED: the heuristic scored below its own threshold here, so "
            "the dorsal call rests on reading somite striation and yolk position off this image, "
            "not on a measurement. A person should check it."
        )
    else:
        caption += f"   |   dorsal: {entry['dorsal_evidence']['method']}"
    if entry["notes"]:
        shown = entry["notes"][:4]
        caption += "\ncaveats: " + "; ".join(shown)
        if len(entry["notes"]) > len(shown):
            caption += f" [+{len(entry['notes']) - len(shown)} more in the sidecar]"
    figure.text(
        0.008, 0.12 / figure_height, caption,
        fontsize=8.5, color="#222222", va="bottom", wrap=True,
    )
    figure.tight_layout(
        rect=(0, caption_band / figure_height, 1, 1 - title_band / figure_height / 3)
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"orient_{entry['arm']}_{entry['embryo']}_{entry['position']}.png"
    figure.savefig(out_path, dpi=110)
    plt.close(figure)
    return out_path


# --------------------------------------------------------------------------
# Sidecar
# --------------------------------------------------------------------------


def fov_key(entry: dict[str, Any]) -> str:
    return f"{entry['arm']}/{entry['embryo']}/{entry['position']}"


def migrate_provenance(entries: dict[str, Any]) -> list[str]:
    """Rewrite sidecar entries written before the provenance vocabulary existed.

    The first version of this script wrote `source: "override"` and
    `review: "confirmed"` for transforms an *agent* had set after reading its own
    thumbnail. Both labels claimed a human had signed off. Anything carrying those
    legacy values is demoted to the agent vocabulary, and `human_confirmed` is set
    False, because no human review is on record for them.
    """
    changes: list[str] = []
    for key, entry in entries.items():
        before = (entry.get("source"), entry.get("review"))
        if entry.get("source") == "override":
            entry["source"] = SOURCE_AGENT_OVERRIDE
        if entry.get("review") == REVIEW_HUMAN and "human_confirmed" not in entry:
            entry["review"] = REVIEW_AGENT
        if entry.get("review") == "unconfirmed":
            entry["review"] = REVIEW_UNREVIEWED
        if entry.get("review") == "stale-confirmation-transform-changed":
            entry["review"] = REVIEW_STALE
        entry.setdefault("human_confirmed", False)
        if entry.get("reviewed_by") is None and entry["review"] == REVIEW_AGENT:
            entry["reviewed_by"] = "orient-render agent"
        after = (entry.get("source"), entry.get("review"))
        if before != after:
            changes.append(f"{key}: {before[0]}/{before[1]} -> {after[0]}/{after[1]}")
    return changes


def load_sidecar(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    entries = payload.get("fovs", {})
    for line in migrate_provenance(entries):
        logger.warning("migrated legacy provenance -- %s", line)
    return entries


def write_sidecar(path: Path, entries: dict[str, Any]) -> None:
    """Write the sidecar. Overrides survive; the private arrays never land on disk."""
    clean = {
        key: {field: value for field, value in entry.items() if not field.startswith("_")}
        for key, entry in entries.items()
    }
    payload = {
        "schema": "agenticcre-validation/orientation/2",
        "convention": "head left, tail right, dorsal up",
        "transform_order": "rot90_k (counter-clockwise, numpy), then flip_lr, then flip_ud",
        "lossless": ["rot90_k", "flip_lr", "flip_ud"],
        "display_only": ["fine_angle_deg"],
        "warning": (
            "fine_angle_deg interpolates and must not be applied to pixels that feed a "
            "measurement. A flip mirrors the image, which is conventional for lateral views "
            "but destroys true left/right handedness."
        ),
        "review_vocabulary": {
            REVIEW_UNREVIEWED: "nobody has looked at this FOV",
            REVIEW_AGENT: (
                "an agent read the rendered thumbnail and agreed with the transform. "
                "A real check, and NOT a person signing off."
            ),
            REVIEW_HUMAN: "a named human signed off; requires human_confirmed true",
            REVIEW_STALE: (
                "an agent check existed but the recomputed transform changed, so the "
                "check no longer applies"
            ),
        },
        "provenance_note": (
            "human_confirmed is the only field that claims a person was involved. Nothing "
            "in 04_orient.py ever sets it True. Read source together with it: "
            "agent_override means an agent changed the transform after looking at its own "
            "output, which is weaker evidence than it reads like, and weakest on the "
            "dorsoventral axis where the heuristic self-reports low confidence."
        ),
        "override_howto": (
            "Set the transform fields by hand and set source to 'human_override'; later runs "
            "keep that entry. Or run "
            "04_orient.py --set 'arm/embryo/Pos0:rot90_k=1,flip_ud=true'. A human sign-off is "
            "--set 'Pos0:human_confirmed=true,review=confirmed,reviewed_by=<name>'."
        ),
        "batch_caveats": BATCH_CAVEATS,
        "fovs": clean,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")


def apply_set_directives(sidecar: Path, directives: list[str]) -> int:
    """Apply `--set KEY:field=value,...` to the sidecar in place."""
    entries = load_sidecar(sidecar)
    if not entries:
        logger.error("no sidecar at %s; run without --set first", sidecar)
        return 1

    for directive in directives:
        if ":" not in directive:
            logger.error("--set needs KEY:field=value, got %r", directive)
            return 1
        raw_key, assignments = directive.split(":", 1)
        matches = [k for k in entries if k == raw_key] or [
            k for k in entries if k.endswith("/" + raw_key) or raw_key in k
        ]
        if len(matches) != 1:
            logger.error("--set key %r matched %d FOV(s): %s", raw_key, len(matches), sorted(matches) or list(entries))
            return 1
        entry = entries[matches[0]]
        transform_fields = ("rot90_k", "flip_lr", "flip_ud", "fine_angle_deg")
        before = {field: entry.get(field) for field in transform_fields}

        # `notes` is free prose and will contain commas, so it consumes the rest
        # of the directive. Everything before it splits on commas as usual.
        # Match `notes=` only at a field boundary: a bare `find` also matches inside
        # `clear_notes=`, which silently swallowed the rest of the directive.
        note_text = None
        match = re.search(r"(?:^|,)\s*notes=", assignments)
        if match:
            note_text = assignments[match.end() :].strip()
            assignments = assignments[: match.start()].rstrip().rstrip(",")

        for assignment in (a for a in assignments.split(",") if a.strip()):
            if "=" not in assignment:
                logger.error("bad assignment %r in %r", assignment, directive)
                return 1
            field, value = (part.strip() for part in assignment.split("=", 1))
            if field == "notes":
                logger.error("put notes= last; it consumes the rest of the directive")
                return 1
            if field not in OVERRIDE_FIELDS:
                logger.error("field %r is not overridable; allowed: %s", field, sorted(OVERRIDE_FIELDS))
                return 1
            caster = OVERRIDE_FIELDS[field]
            if caster is bool:
                entry[field] = value.lower() in ("1", "true", "yes", "y")
            elif caster is int:
                entry[field] = int(value) % 4 if field == "rot90_k" else int(value)
            elif caster is float:
                entry[field] = float(value)
            else:
                entry[field] = value

        # `clear_notes` exists so a note can be corrected, not only added. Notes are
        # carried across runs, so a wrongly worded one would otherwise be permanent.
        # The auto notes are regenerated on the next run, so clearing loses nothing.
        if entry.pop("clear_notes", False):
            entry["notes"] = []
        if note_text:
            entry.setdefault("notes", []).append(note_text)

        if entry.get("review") not in REVIEW_VALUES:
            logger.error("review must be one of %s, got %r", list(REVIEW_VALUES), entry.get("review"))
            return 1

        # The guard that makes the vocabulary mean something. Claiming human review
        # requires naming the human, and an agent name is not a human name.
        reviewer = (entry.get("reviewed_by") or "").strip()
        claims_human = bool(entry.get("human_confirmed")) or entry.get("review") == REVIEW_HUMAN
        if claims_human:
            if not reviewer or "agent" in reviewer.lower():
                logger.error(
                    "human_confirmed / review=confirmed needs reviewed_by set to a person; got %r. "
                    "An agent that checked its own thumbnail should use "
                    "review=%s,reviewed_by=<agent name> instead.",
                    reviewer or None, REVIEW_AGENT,
                )
                return 1
            entry["human_confirmed"] = True
            entry["review"] = REVIEW_HUMAN
        else:
            entry["human_confirmed"] = False
        # Confirming a correct auto proposal is not an override. Only a changed
        # transform pins the entry against recomputation; a bare review=confirmed
        # leaves the heuristics live so a later code fix still gets applied.
        changed = {f: entry.get(f) for f in transform_fields} != before
        if changed:
            entry["source"] = (
                SOURCE_HUMAN_OVERRIDE if entry.get("human_confirmed") else SOURCE_AGENT_OVERRIDE
            )
        action = "override" if changed else "annotate"
        print(
            f"{action} {matches[0]}: rot90_k={entry['rot90_k']} flip_lr={entry['flip_lr']} "
            f"flip_ud={entry['flip_ud']} fine_angle_deg={entry['fine_angle_deg']} "
            f"source={entry['source']} review={entry.get('review')} "
            f"reviewed_by={entry.get('reviewed_by')!r} human_confirmed={entry.get('human_confirmed')}"
        )

    write_sidecar(sidecar, entries)
    print(f"\nwrote {sidecar}")
    return 0


# --------------------------------------------------------------------------
# Self tests
# --------------------------------------------------------------------------


def test_round_trip(sample: np.ndarray) -> list[str]:
    """Assert transform-then-inverse returns bit-identical pixels, for all 16 combos."""
    lines = []
    failures = 0
    for rot90_k in range(4):
        for flip_lr in (False, True):
            for flip_ud in (False, True):
                forward = apply_lossless(sample, rot90_k, flip_lr, flip_ud)
                back = np.ascontiguousarray(apply_inverse(forward, rot90_k, flip_lr, flip_ud))
                identical = back.shape == sample.shape and np.array_equal(back, sample)
                bitwise = identical and back.tobytes() == sample.tobytes()
                if not bitwise:
                    failures += 1
                lines.append(
                    f"  rot90_k={rot90_k} flip_lr={flip_lr!s:<5} flip_ud={flip_ud!s:<5} "
                    f"shape {sample.shape} -> {forward.shape} -> {back.shape}   "
                    f"array_equal={identical!s:<5} bytes_identical={bitwise!s:<5} "
                    f"{'OK' if bitwise else 'FAIL'}"
                )
    lines.append(f"  {16 - failures}/16 combinations bit-identical")
    if failures:
        raise AssertionError("\n".join(lines) + "\nround trip is NOT lossless")
    return lines


def test_point_map(shape: tuple[int, int] = (7, 11)) -> list[str]:
    """Assert `transform_point` agrees with `apply_lossless` on every pixel.

    The transform is chosen by searching the eight lossless combinations and
    checking each against the landmarks, so a disagreement between the point
    map and the array operation would pick a mirrored orientation and report it
    as verified. This test is what stops that.
    """
    checked = 0
    for rot90_k in range(4):
        for flip_lr in (False, True):
            for flip_ud in (False, True):
                for y in range(shape[0]):
                    for x in range(shape[1]):
                        marker = np.zeros(shape, dtype=np.uint8)
                        marker[y, x] = 1
                        moved = apply_lossless(marker, rot90_k, flip_lr, flip_ud)
                        where = np.argwhere(moved == 1)[0]
                        predicted = transform_point((y, x), shape, rot90_k, flip_lr, flip_ud)
                        if (int(where[0]), int(where[1])) != (int(predicted[0]), int(predicted[1])):
                            raise AssertionError(
                                f"point map disagrees at ({y},{x}) for k={rot90_k} "
                                f"lr={flip_lr} ud={flip_ud}: array says {tuple(where)}, "
                                f"transform_point says {predicted}"
                            )
                        checked += 1
    return [f"  transform_point matches apply_lossless on all {checked} pixel/transform pairs"]


def run_selftests(sample: np.ndarray | None) -> int:
    print("=" * 78)
    print("SELF TEST 1: lossless round trip (synthetic uint16, non-square, asymmetric)")
    print("=" * 78)
    synthetic = (np.arange(6 * 10, dtype=np.uint16).reshape(6, 10) * 997).astype(np.uint16)
    for line in test_round_trip(synthetic):
        print(line)

    if sample is not None:
        print()
        print("=" * 78)
        print(f"SELF TEST 2: lossless round trip on real pixels, shape {sample.shape} {sample.dtype}")
        print("=" * 78)
        for line in test_round_trip(sample):
            print(line)

    print()
    print("=" * 78)
    print("SELF TEST 3: transform_point agrees with apply_lossless")
    print("=" * 78)
    for line in test_point_map():
        print(line)
    print()
    print("ALL SELF TESTS PASSED")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def read_manifest(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=str(DEFAULT_BASE), help=f"validation base directory (default: {DEFAULT_BASE})")
    parser.add_argument("--manifest", default=None, help="manifest CSV (default: <base>/manifest.csv)")
    parser.add_argument("--sidecar", default=None, help=f"orientation sidecar (default: <base>/{SIDECAR_NAME})")
    parser.add_argument("--qc-dir", default=None, help="thumbnail directory (default: <base>/qc)")
    parser.add_argument("--downsample", type=int, default=DOWNSAMPLE, help=f"segmentation stride (default: {DOWNSAMPLE})")
    parser.add_argument("--no-thumbnails", action="store_true", help="skip the review thumbnails")
    parser.add_argument("--force-recompute", action="store_true", help="recompute FOVs whose sidecar entry is an override")
    parser.add_argument("--selftest", action="store_true", help="run the round-trip and point-map tests and exit")
    parser.add_argument("--set", dest="set_directives", action="append", default=[],
                        help="override a FOV: 'arm/embryo/Pos0:rot90_k=1,flip_ud=true'")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args(argv)


def print_report(entries: dict[str, Any], sidecar: Path, thumbnails: dict[str, Path]) -> None:
    print()
    print("=" * 78)
    print("PROPOSED ORIENTATION TRANSFORMS")
    print("=" * 78)
    columns = [("fov", 26), ("source", 16), ("review", 22), ("human?", 7), ("rot90_k", 8),
               ("flip_lr", 8), ("flip_ud", 8), ("fine_deg", 9), ("A-P", 7), ("D-V", 7)]
    print("  ".join(name.ljust(width) for name, width in columns))
    print("  ".join("-" * width for _, width in columns))
    for key in sorted(entries):
        entry = entries[key]
        grades = entry.get("confidence_per_axis", {})
        cells = [
            key[:26], entry["source"], entry.get("review", "")[:22],
            "YES" if entry.get("human_confirmed") else "no",
            str(entry["rot90_k"]), str(entry["flip_lr"]), str(entry["flip_ud"]),
            f"{entry['fine_angle_deg']:+.1f}",
            grades.get("anterior_posterior", entry["confidence"]),
            grades.get("dorsal_ventral", "-"),
        ]
        print("  ".join(text.ljust(width) for text, (_, width) in zip(cells, columns)))

    print()
    for key in sorted(entries):
        entry = entries[key]
        print(f"{key}")
        if entry["source"] in OVERRIDE_SOURCES:
            label = (
                "human override"
                if entry["source"] == SOURCE_HUMAN_OVERRIDE
                else "AGENT override, no human review"
            )
            print(f"  source          {label} (review: {entry.get('review', 'unset')}, "
                  f"reviewed_by: {entry.get('reviewed_by')!r}, "
                  f"human_confirmed: {bool(entry.get('human_confirmed'))})")
            if "auto_proposal" in entry:
                auto = entry["auto_proposal"]
                print(f"  auto proposal   rot90_k={auto['rot90_k']} flip_lr={auto['flip_lr']} "
                      f"flip_ud={auto['flip_ud']} -- superseded by the override above")
        marks = entry["landmarks_downsampled"]
        step = entry["downsample"]
        print(f"  anterior        {entry['anterior_evidence']['decided_by']}")
        thickness = entry["anterior_evidence"]["thickness"]
        proximity = entry["anterior_evidence"]["yolk_proximity"]
        print(f"                  cue thickness      ratio {thickness['ratio']:.2f}  picks {thickness['picks']}")
        print(f"                  cue yolk proximity ratio {proximity['ratio']:.2f}  picks {proximity['picks']}"
              f"  (disk not clipped: {proximity['disk_not_truncated_by_frame']}, "
              f"placement verified: {proximity['disk_placement_verified']})")
        dorsal = entry["dorsal_evidence"]
        print(f"  dorsal          {dorsal['method']}")
        suffix = "" if dorsal["projection_px"] is not None else "  [NOT a measurement]"
        print(f"                  projection {dorsal['projection_px_unplaced']:+.1f} px across the "
              f"axis, alignment {dorsal['alignment_unplaced']:.2f} (need > 0.50){suffix}, "
              f"trunk area {dorsal['trunk_area_px']} px, confident={dorsal['confident']}")
        grades = entry.get("confidence_per_axis", {})
        if grades:
            print(f"  grade           anterior-posterior {grades['anterior_posterior'].upper()}, "
                  f"dorsal-ventral {grades['dorsal_ventral'].upper()} "
                  f"-> combined {grades['combined'].upper()}")
        print(f"  landmarks       head {tuple(marks['head_yx'])} tail {tuple(marks['tail_yx'])} "
              f"yolk {tuple(marks['yolk_centre_yx'])} r={marks['yolk_radius_px']:.0f} "
              f"(downsampled by {step}; x{step} for full resolution)")
        reference = entry["regionprops_reference_only"]
        print(f"  regionprops     orientation {reference['orientation_deg']:+.1f} deg, "
              f"eccentricity {reference['eccentricity']:.2f}, axis ratio {reference['axis_ratio']:.2f} "
              "(reported, NOT used)")
        for note in entry["notes"]:
            print(f"  caveat          {note}")
        if key in thumbnails:
            print(f"  thumbnail       {thumbnails[key]}")
        print()

    print(f"sidecar: {sidecar}")

    human = sum(1 for entry in entries.values() if entry.get("human_confirmed"))
    agent = sum(1 for entry in entries.values() if entry.get("review") == REVIEW_AGENT)
    weak_dorsal = [
        key
        for key, entry in entries.items()
        if entry.get("confidence_per_axis", {}).get("dorsal_ventral") == "low"
    ]
    print(f"human_confirmed: {human} of {len(entries)} FOV(s)   "
          f"agent_vision_checked only: {agent} of {len(entries)}")

    print()
    print("=" * 78)
    print(f"HUMAN REVIEW OUTSTANDING: {len(entries) - human} of {len(entries)} FOV(s)")
    print("=" * 78)
    for key in sorted(entries):
        entry = entries[key]
        if entry.get("human_confirmed"):
            continue
        grades = entry.get("confidence_per_axis", {})
        print(f"  {key:<30} source {entry['source']:<16} review {entry.get('review')}")
        print(f"  {'':<30} A-P {grades.get('anterior_posterior', '?').upper()}, "
              f"D-V {grades.get('dorsal_ventral', '?').upper()}")
    if weak_dorsal:
        print()
        print(f"  The dorsoventral call is LOW confidence on {len(weak_dorsal)} of {len(entries)} "
              "FOV(s). Where an")
        print("  agent set the transform, that call rests on reading somite striation off the")
        print("  thumbnail, not on the heuristic, which scored below its own threshold.")
    print()
    print("  A person signs off with:")
    print("    04_orient.py --set '<FOV>:human_confirmed=true,review=confirmed,reviewed_by=<name>'")
    print("  or corrects it first:")
    print("    04_orient.py --set '<FOV>:rot90_k=<0-3>,flip_ud=<bool>,human_confirmed=true,"
          "review=confirmed,reviewed_by=<name>'")
    print("=" * 78)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)

    base = Path(args.base)
    manifest_path = Path(args.manifest) if args.manifest else base / "manifest.csv"
    sidecar = Path(args.sidecar) if args.sidecar else base / SIDECAR_NAME
    qc_dir = Path(args.qc_dir) if args.qc_dir else base / "qc"

    if args.set_directives:
        return apply_set_directives(sidecar, args.set_directives)

    if not manifest_path.is_file():
        logger.error("no manifest at %s; run 01_probe.py first", manifest_path)
        return 1
    rows = read_manifest(manifest_path)
    if not rows:
        logger.error("manifest %s has no rows", manifest_path)
        return 1

    if args.selftest:
        sample = None
        try:
            with tifffile.TiffFile(Path(rows[0]["path"]), _multifile=False) as handle:
                store = zarr.open(handle.series[0].aszarr(), mode="r")
                sample = np.asarray(store[0, 0])[:512, :640]
        except (OSError, ValueError, KeyError) as exc:
            logger.warning("could not read real pixels for the round-trip test: %s", exc)
        return run_selftests(sample)

    existing = load_sidecar(sidecar)
    entries: dict[str, Any] = {}
    thumbnails: dict[str, Path] = {}
    failures: list[tuple[str, str]] = []

    for row in rows:
        key = f"{row['arm']}/{row['embryo']}/{row['position']}"
        previous = existing.get(key)
        overridden = (
            bool(previous)
            and previous.get("source") in OVERRIDE_SOURCES
            and not args.force_recompute
        )

        # An overridden FOV is still segmented, because the thumbnail needs the
        # mask and the landmarks to draw. Only the transform is taken from the
        # override -- without a redrawn thumbnail a correction cannot be checked.
        logger.info("%s: segmenting%s", key, " (transform from the override)" if overridden else " and proposing an orientation")
        try:
            entry = orient_fov(row, step=args.downsample)
        except (OSError, ValueError) as exc:
            logger.error("%s: %s", key, exc)
            failures.append((key, str(exc)))
            continue

        if overridden:
            auto = {
                field: entry[field] for field in ("rot90_k", "flip_lr", "flip_ud", "fine_angle_deg")
            }
            entry["auto_proposal"] = auto
            carried = (
                "rot90_k", "flip_lr", "flip_ud", "fine_angle_deg",
                "review", "reviewed_by", "human_confirmed",
            )
            for field in carried:
                if field in previous:
                    entry[field] = previous[field]
            entry["source"] = previous["source"]
            notes = list(entry["notes"]) + list(previous.get("notes", []))
            notes.append(
                "the heuristic evidence in this entry describes the auto proposal, which the "
                "override replaced"
            )
            if auto != {f: entry[f] for f in ("rot90_k", "flip_lr", "flip_ud", "fine_angle_deg")}:
                notes.append(f"override differs from the auto proposal {auto}")
            # Notes are carried forward every run, so they duplicate without this.
            # dict.fromkeys keeps first-seen order, unlike set().
            entry["notes"] = list(dict.fromkeys(notes))
        elif previous and previous.get("review") in (REVIEW_AGENT, REVIEW_HUMAN):
            # A review applies to a transform, not to a FOV. Keep it only if
            # recomputation produced the same transform; otherwise the reviewer
            # signed off on something the code no longer proposes.
            same = all(
                previous.get(field) == entry[field] for field in ("rot90_k", "flip_lr", "flip_ud")
            )
            if same:
                entry["review"] = previous["review"]
                entry["reviewed_by"] = previous.get("reviewed_by")
                entry["human_confirmed"] = bool(previous.get("human_confirmed"))
            else:
                entry["review"] = REVIEW_STALE
                entry["reviewed_by"] = previous.get("reviewed_by")
                entry["human_confirmed"] = False
            entry["notes"] = list(dict.fromkeys(entry["notes"] + list(previous.get("notes", []))))

        entries[key] = entry
        if not args.no_thumbnails:
            thumbnails[key] = write_thumbnail(entry, qc_dir)
            logger.info("%s: thumbnail -> %s", key, thumbnails[key])

    if not entries:
        logger.error("no FOV could be oriented")
        return 1

    write_sidecar(sidecar, entries)
    print_report(entries, sidecar, thumbnails)

    if failures:
        print()
        print("=" * 78)
        print(f"ERROR: {len(failures)} FOV(s) failed")
        print("=" * 78)
        for key, message in failures:
            print(f"  {key}: {message}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
