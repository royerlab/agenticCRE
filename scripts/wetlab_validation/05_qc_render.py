#!/usr/bin/env python3
"""Stage 5: render QC panels and contact sheets in the oriented frame.

Three kinds of output, all under `qc/`:

    panels/         one standalone PNG per FOV per channel per variant. Image
                    pixels only -- no title, no arrows, no axes, no padding --
                    for dropping straight into a slide.
    panels/panel_index.csv
                    one row per panel with the metadata a caption needs, so a
                    deck can be written without re-deriving anything.
    qc_<fov>.png    a composite contact sheet per FOV, and one for the stitched
                    tbxta pair.
    README.md       every caveat, keyed by FOV. The figures carry only what a
                    reader needs to interpret the panel; the hedging lives here.

Plane selection, and the bug it exists to fix
---------------------------------------------
An earlier version took the first N planes of each stack as its "matched"
projection. That silently inverted the figure's main message. The randomseed
stack's first planes are focused on the dish rather than the embryo and are
near-saturated: plane 0's off-embryo GFP background is 1.83x that stack's
median, plane 1 is 1.22x, plane 2 is 1.07x. Taking indices 0-10 pulled all three
in, and the maximum projection carried plane 0's background across the whole
frame. The rendered offset between arms was +3410 counts, 34% of the display
span, which reads as "the design arm is much brighter and hazier". On in-focus
planes the two arms agree to about 1%. The entire apparent difference was one
bad plane bleeding through a maximum.

So the window is chosen per FOV by measurement, never by position:

    1. Profile every plane: off-embryo background (median of four 10% corner
       patches) and focus (mean local variance).
    2. Flag a plane contaminated when its background exceeds that stack's median
       background by more than `--bg-ratio-threshold` (default 1.05). A robust
       z-score is not usable here -- the background is so stable that the MAD is
       12 counts on one stack and 0 on another, so every plane scores as an
       outlier.
    3. Take the longest contiguous run of clean planes.
    4. Use the same plane COUNT for every FOV, the smallest available, and centre
       each FOV's window on its own sharpest plane.

The result is reported per FOV, on the figure and in the README, including which
planes were dropped and the background offset that survives. That offset is
checked: the run fails if it exceeds 5% of the GFP display span.

Contrast: two modes, and they are not interchangeable
----------------------------------------------------
    _shared   one display range computed once across every FOV in the run.
              THE ONLY VARIANT VALID FOR COMPARING ARMS.
    _auto     per-image percentile stretch. PRESENTATION ONLY.

Per-image autoscaling divides each image by its own brightness, which pulls the
design arm's apparent signal toward the positive control and manufactures an
agreement that is not in the data. There is no negative control in this batch,
so there is no measured GFP floor to anchor against either.

The shared range is verified rather than asserted. An earlier check compared the
same dict against itself once per FOV -- it asked whether a constant was
constant, and it passed when the panels were deliberately driven with three
different ranges. Every panel now maps through its own `Normalize`, the limits
are read back off that object after it has been used, and the comparison runs
BEFORE any PNG is written so a failure leaves nothing bad on disk.
`--selftest` drives two panels with mismatched limits and asserts the check
fails.

Projection: three variants
--------------------------
    mip_matched_focus  MIP over the focus-selected clean window described above.
                       Equal plane count across arms. COMPARE ARMS HERE.
    mip_all            MIP over every plane, contamination included. The raw
                       record, not valid for comparing arms.
    edf_clean          extended depth of field over the clean planes: per pixel,
                       the value from whichever of them has the highest local
                       variance. GFP ONLY, DISPLAY ONLY.

EDF honours the contamination filter, and an earlier version did not. It ran the
focus measure over all 16 planes, and dish debris is genuinely sharp, so the
argmax preferred plane 0 over the embryo. On randomseed/embryo1/Pos0, 99.9% of
that panel's pixels came from plane 0 alone. It rendered like the all-planes MIP
because it nearly was one: 29.80% of its pixels sat above vmax on the shared
range, against 29.88% for the all-planes MIP and 0.02% for the focus-window MIP.
The label said EDF and the pixels were one bad plane. Over the clean planes the
same panel clips 0.02% and spreads its choices evenly, about 10% of the frame per
plane.

EDF draws from the whole clean run, not from the MIP's window: planes 3-15 on
that stack, 13 of them, where the MIP uses 3-12 and 10. The matched count exists
only to equalise plane counts between arms, and only the MIP compares arms, so
restricting EDF to it would discard clean depth for a constraint that does not
apply to it. Reaching sharpness through more depth than one plane covers is what
EDF is for. The count therefore differs per FOV, and every EDF panel names its
own plane range.

EDF is still not produced for brightfield, but the measurement that used to
justify that is withdrawn. It read a 3.9x brightness ratio across z in a 60x60
tail window and named plane 0 as the sharpest plane there -- both taken over all
planes, so both were the contamination talking. Over the clean planes, 90 such
windows span 1.05x at the median and 1.64x at worst, and the brightfield plane
choice is no more scattered than the GFP one: 13 distinct planes each, and the
same 11-plane spread from p5 to p95. So no measurement here argues against a
brightfield EDF. It stays absent because nothing needs it -- GFP carries the
comparison, the brightfield MIP is the established brightfield panel, and this
change did not evaluate a brightfield EDF, so it does not add one.

Depth spanned by N planes at step s is (N - 1) * s, not N * s. Eleven planes at
20 um span 200 um. Every caption in an earlier version was one z-step too large.

Colour
------
GFP renders through a black-to-green ramp, brightfield stays greyscale. The
ramp's anchor colours increase in relative luminance, and luminance is linear in
RGB, so the ramp is monotonic in luminance: it survives conversion to greyscale
and it reads as intensity rather than hue for a red-green colourblind viewer.

Stitching
---------
The tbxta embryo does not fit one field of view, so its two stage positions are
stitched for display. The offset is measured from the images by normalised cross
correlation over a wide 2D shift search, not taken from metadata, and it is
cross-checked against the stage dY. DISPLAY ONLY: the overlap is double-counted
by construction and the blended pixels are interpolated between two tiles.

No scale bar
------------
`pixel_size_um` in the metadata reads 0.14, which is stale. The tile geometry
gives the real value, about 0.73 um/px. That goes in the README as
measured-not-metadata, but no scale bar is drawn until the wet lab confirms the
objective.

Usage:
    python scripts/wetlab_validation/05_qc_render.py
    python scripts/wetlab_validation/05_qc_render.py --selftest
    python scripts/wetlab_validation/05_qc_render.py --bg-ratio-threshold 1.02
    python scripts/wetlab_validation/05_qc_render.py --no-edf --no-stitch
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
from matplotlib.colors import LinearSegmentedColormap, Normalize
from scipy.ndimage import median_filter, uniform_filter
from scipy.ndimage import rotate as ndi_rotate


def _load_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_HERE = Path(__file__).resolve().parent
# `import _io` returns the CPython builtin behind the stdlib `io`, which outranks
# every sys.path entry. Both siblings therefore load by file location.
_io = _load_module(_HERE / "_io.py", "wetlab_validation_io")
_orient = _load_module(_HERE / "04_orient.py", "wetlab_validation_orient")

apply_lossless = _orient.apply_lossless
classify_channels = _io.classify_channels

logger = logging.getLogger("wetlab_validation.qc_render")

DEFAULT_BASE = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
SIDECAR_NAME = "orientation.json"

ROLE_OF_ARM = {
    "tbxta": "POSITIVE CONTROL (known notochord driver)",
    "randomseed": "DESIGN UNDER TEST (optimised from a random seed)",
}
UNKNOWN_ROLE = "role not recorded in the manifest"

# Camera sensor pitch, used only to turn a measured um/px into an objective
# magnification for the README. Stated as an assumption there, not as fact.
SENSOR_PITCH_UM = 3.45

# The residual cross-arm background offset the plane selection must achieve,
# as a fraction of the GFP display span. The contaminated run sat at 0.34.
MAX_BACKGROUND_OFFSET_FRACTION = 0.05

PROJECTIONS = ("mip_matched_focus", "mip_all", "edf_clean")
PROJECTION_LABEL = {
    "mip_matched_focus": "MIP, focus-selected window",
    "mip_all": "MIP, all planes",
    # Named for the plane set it uses, and renamed from `edf_all` when it stopped
    # using every plane. Panels from the old name are left on disk and reported as
    # stale rather than deleted; this script never removes a file.
    "edf_clean": "EDF, clean planes",
}


# --------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------

# Anchors chosen so relative luminance rises monotonically. Luminance is linear
# in RGB and the ramp interpolates linearly in RGB, so monotone anchors give a
# monotone ramp -- the panel still reads as intensity in greyscale, and for a
# red-green colourblind viewer the intensity ramp carries the information rather
# than the hue. `test_green_lut_monotonic` checks it rather than trusting it.
GREEN_ANCHORS = [
    (0.000, 0.000, 0.000),
    (0.000, 0.350, 0.050),
    (0.150, 0.750, 0.150),
    (0.850, 1.000, 0.700),
]
GFP_CMAP = LinearSegmentedColormap.from_list("gfp_green", GREEN_ANCHORS, N=256)
BF_CMAP = plt.get_cmap("gray")


def relative_luminance(rgb: np.ndarray) -> np.ndarray:
    """Rec. 709 relative luminance, linear in RGB."""
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def cmap_for(channel: str) -> Any:
    return GFP_CMAP if channel == "gfp" else BF_CMAP


# --------------------------------------------------------------------------
# Plane profiling and window selection
# --------------------------------------------------------------------------


def corner_background(plane: np.ndarray, fraction: float = 0.10) -> float:
    """Median of four corner patches: the off-embryo level of one plane.

    Corners rather than a low percentile of the whole frame, because a plane
    focused on the dish is bright everywhere including over the specimen, and a
    percentile of the whole frame partly tracks the specimen.
    """
    height = max(1, int(plane.shape[0] * fraction))
    width = max(1, int(plane.shape[1] * fraction))
    patches = [
        plane[:height, :width], plane[:height, -width:],
        plane[-height:, :width], plane[-height:, -width:],
    ]
    return float(np.median(np.concatenate([patch.ravel() for patch in patches])))


def focus_score(plane: np.ndarray, window: int = 15, step: int = 4) -> float:
    """Mean local variance: how much detail a plane resolves."""
    small = plane[::step, ::step].astype(np.float32)
    mean = uniform_filter(small, window)
    mean_of_squares = uniform_filter(small * small, window)
    return float(np.mean(np.maximum(mean_of_squares - mean * mean, 0.0)))


def _plane_reader(handle: Any, channel: int) -> tuple[Any, int, str]:
    """Return (plane getter, plane count, axes) for one channel of an OME-TIFF."""
    series = handle.series[0]
    axes = series.axes
    store = zarr.open(series.aszarr(), mode="r")
    if axes == "ZCYX":
        return (lambda i: np.asarray(store[i, channel])), store.shape[0], axes
    if axes == "CZYX":
        return (lambda i: np.asarray(store[channel, i])), store.shape[1], axes
    if axes == "CYX":
        return (lambda i: np.asarray(store[channel])), 1, axes
    raise ValueError(f"unsupported axis order {axes!r}; extend this reader")


def profile_planes(path: Path, gfp_channel: int) -> dict[str, Any]:
    """Measure per-plane background and focus on the GFP channel.

    GFP drives the selection because it is the channel the comparison rests on,
    and because its off-embryo background is the quantity the contamination
    corrupts. `_multifile=False` is mandatory: without it a multi-file OME series
    follows its sibling stage positions and profiles a different embryo.
    """
    with tifffile.TiffFile(path, _multifile=False) as handle:
        plane_of, n_planes, axes = _plane_reader(handle, gfp_channel)
        background = []
        focus = []
        for index in range(n_planes):
            plane = plane_of(index)
            background.append(corner_background(plane))
            focus.append(focus_score(plane))
    return {
        "n_planes": n_planes,
        "axes": axes,
        "background": background,
        "focus": focus,
        "median_background": float(np.median(background)),
    }


def flag_contaminated(profile: dict[str, Any], ratio_threshold: float) -> dict[str, Any]:
    """Flag planes whose off-embryo background sits above the stack median.

    A relative threshold, not a robust z-score. The background here is stable to
    within about 20 counts, so the MAD is 12 on one stack and exactly 0 on
    another, and a MAD-scaled score calls every plane an outlier. A ratio is
    interpretable and it transfers to later batches.
    """
    background = np.asarray(profile["background"], dtype=float)
    median = profile["median_background"]
    ratios = background / median if median > 0 else np.ones_like(background)
    flagged = [int(i) for i, r in enumerate(ratios) if r > ratio_threshold]
    return {
        "flagged": flagged,
        "ratios": [round(float(r), 4) for r in ratios],
        "clean": [int(i) for i in range(len(background)) if i not in set(flagged)],
        "threshold": ratio_threshold,
    }


def longest_contiguous_run(indices: list[int]) -> list[int]:
    """Longest run of consecutive integers in a sorted list."""
    if not indices:
        return []
    best: list[int] = []
    current = [indices[0]]
    for previous, value in zip(indices, indices[1:]):
        if value == previous + 1:
            current.append(value)
        else:
            best = current if len(current) > len(best) else best
            current = [value]
    return current if len(current) > len(best) else best


def choose_window(run: list[int], focus: list[float], count: int) -> list[int]:
    """Pick `count` consecutive planes from `run`, centred on its sharpest plane.

    Centring on focus rather than on an index is the whole point: the window has
    to follow where the specimen actually is in z, which differs per FOV because
    the arms sit at different stage heights.
    """
    if not run:
        return []
    count = min(count, len(run))
    sharpest = max(run, key=lambda i: focus[i])
    start = sharpest - count // 2
    start = max(run[0], min(start, run[-1] - count + 1))
    return list(range(start, start + count))


# --------------------------------------------------------------------------
# Projections
# --------------------------------------------------------------------------


def _local_variance(plane: np.ndarray, size: int) -> np.ndarray:
    mean = uniform_filter(plane, size)
    mean_of_squares = uniform_filter(plane * plane, size)
    return np.maximum(mean_of_squares - mean * mean, 0.0)


def choose_edf_planes(flags: dict[str, Any]) -> list[int]:
    """The plane set EDF may draw from: the longest contiguous run of clean planes.

    This function is the link the earlier version was missing. The contamination
    filter was already measuring which planes are focused on the dish, the MIP was
    already dropping them, and EDF alone ran over every plane. Dish debris is
    genuinely sharp, so the focus argmax preferred it and the EDF panel came out
    blown out in the same way the all-planes MIP is.

    The clean run, not the MIP's matched window. Those are two different sets and
    the difference is deliberate. `choose_window` narrows this same run to a plane
    COUNT matched across FOVs, because a maximum over more planes collects more
    signal and an unequal count would put an acquisition artefact into a cross-arm
    comparison. EDF compares nothing -- it is GFP display only, marked
    `measurement_valid=False` -- and reaching sharpness through more depth than one
    plane covers is the whole reason it exists. Restricting it to the matched
    window would throw away clean depth for a constraint that does not apply to
    it. On this batch that is 13 planes against the MIP's 10.

    The count therefore differs per FOV, so every EDF panel names its own plane
    range rather than relying on a batch-wide number.

    A ratio against the median always leaves at least half the planes at or below
    1.0, so the clean set is never empty and this never returns [].
    """
    return longest_contiguous_run(flags["clean"])


def extended_depth_of_field(
    plane_of: Any,
    planes: list[int],
    focus_window: int,
    dtype: Any,
    smooth: int = 9,
) -> np.ndarray:
    """Per pixel, the value from whichever of `planes` resolves the most detail.

    `planes` is the set EDF may draw from and it is required, because handing this
    every plane is the defect described in `choose_edf_planes` rather than a
    sensible default. Planes are pulled through `plane_of` one at a time, so peak
    memory stays at a few plane-sized arrays.
    """
    if not planes:
        raise ValueError("extended_depth_of_field needs at least one candidate plane")
    order = sorted(set(planes))

    best_focus = None
    best_index = None
    for index in order:
        plane = plane_of(index).astype(np.float32)
        focus = _local_variance(plane, focus_window)
        if best_focus is None:
            best_focus = focus
            # Seed with the first CANDIDATE plane, not plane 0. A zero-filled map
            # hands every never-beaten pixel to plane 0, which on this batch is the
            # dish-focused plane the candidate set exists to exclude -- the bug
            # would survive the filter through the initialiser.
            best_index = np.full(plane.shape, index, dtype=np.int16)
        else:
            sharper = focus > best_focus
            best_focus[sharper] = focus[sharper]
            best_index[sharper] = index

    # Median-filter the plane choice before gathering. In flat background the local
    # variance is near-identical across planes, so the argmax is noise and gathering
    # it directly speckles the panel with pixels from unrelated planes. A second
    # pass gathers from the smoothed map. A median of members of `order` is itself a
    # member, so smoothing cannot introduce a plane outside the candidate set.
    best_index = median_filter(best_index, size=smooth, mode="nearest")

    edf = np.zeros(best_index.shape, dtype=dtype)
    gathered = np.zeros(best_index.shape, dtype=bool)
    for index in order:
        chosen = best_index == index
        if chosen.any():
            edf[chosen] = plane_of(index)[chosen]
            gathered |= chosen
    if not gathered.all():
        raise ValueError(
            f"EDF left {int((~gathered).sum())} pixel(s) unassigned, so the index map holds a "
            f"plane outside the candidate set {order}. Those pixels would render as black."
        )
    return edf


def read_projections(
    path: Path,
    channel: int,
    window: list[int],
    want_edf: bool,
    edf_window: int = 15,
    edf_planes: list[int] | None = None,
) -> dict[str, Any]:
    """Return the projections of one channel: all planes, the window, and EDF.

    `window` is the matched clean window the comparison MIP uses. `edf_planes` is
    the wider clean set EDF draws from, and it is mandatory when `want_edf` so that
    no caller can reinstate the all-planes EDF by omitting an argument.

    The maxima fold in plane by plane, so peak memory is a few plane-sized arrays
    rather than the whole 160 MB field of view.
    """
    if want_edf and not edf_planes:
        raise ValueError("want_edf needs edf_planes; EDF must not fall back to every plane")
    selected = set(window)
    with tifffile.TiffFile(path, _multifile=False) as handle:
        plane_of, n_planes, axes = _plane_reader(handle, channel)

        mip_all = None
        mip_window = None
        for index in range(n_planes):
            plane = plane_of(index)
            mip_all = plane if mip_all is None else np.maximum(mip_all, plane)
            if index in selected:
                mip_window = plane if mip_window is None else np.maximum(mip_window, plane)

        edf = (
            extended_depth_of_field(plane_of, edf_planes, edf_window, mip_all.dtype)
            if want_edf else None
        )

    return {
        "mip_matched_focus": mip_window,
        "mip_all": mip_all,
        "edf_clean": edf,
        "n_planes": n_planes,
        "axes": axes,
    }


def parse_exposure(field: str) -> dict[str, float]:
    """Parse the manifest's `Name=ms|Name=ms` exposure column."""
    exposures: dict[str, float] = {}
    for item in (field or "").split("|"):
        if "=" not in item:
            continue
        name, value = item.split("=", 1)
        try:
            exposures[name.strip()] = float(value)
        except ValueError:
            continue
    return exposures


def depth_um(n_planes: int, z_step_um: float) -> float:
    """Depth spanned by N planes at a given step.

    N planes span (N - 1) steps, not N. Eleven planes at 20 um span 200 um. An
    earlier version multiplied by N and every caption was one step too large.
    """
    return max(0, n_planes - 1) * z_step_um


def panel_planes(projection: str, window: dict[str, Any]) -> list[int]:
    """The plane indices one panel of one FOV holds.

    Three projections, three plane sets. EDF has its own entry because it is
    neither the matched window nor every plane: it draws from the whole clean run.
    An earlier version had two branches and EDF fell through to the all-planes one,
    so its panels claimed 16 planes while running over all 16 as well -- the label
    was accurate and the projection was wrong.
    """
    if projection == "mip_matched_focus":
        return list(window["window"])
    if projection == "edf_clean":
        return list(window["edf_planes"])
    return list(range(window["n_planes"]))


def plane_report(
    plane_lists: list[list[int]], z_step_um: float, per_tile: bool
) -> dict[str, str]:
    """Describe which planes a panel holds, with one entry per contributing tile.

    A stitched panel holds one plane set per tile and they need not agree. The
    matched MIP window is equal in COUNT by construction but not in position, and
    each tile's EDF draws from its own clean run, which is 10 planes on one tbxta
    position and 11 on the other. Naming only the first tile's range would mislabel
    the second, so both are named.

    Each field collapses on its own. The stitched MIP is 10 planes on both tiles at
    1-10 and 0-9, which reads as "10 planes (1-10 / 0-9)" rather than repeating the
    count; the stitched EDF differs in both and reports both.
    """
    def joined(values: Any) -> str:
        return " / ".join(dict.fromkeys(values))

    counts = joined(str(len(planes)) for planes in plane_lists)
    ranges = joined(f"{planes[0]}-{planes[-1]}" for planes in plane_lists)
    depths = joined(f"{depth_um(len(planes), z_step_um):g}" for planes in plane_lists)
    span_text = f"{ranges} per tile" if per_tile else ranges
    return {
        "n_planes": counts,
        "indices": span_text,
        "depth": depths,
        "text": f"{counts} planes ({span_text}), {depths} um",
    }


# --------------------------------------------------------------------------
# Display ranges
# --------------------------------------------------------------------------


def shared_display_range(images: list[np.ndarray], low: float, high: float) -> dict[str, Any]:
    """One display range for a channel, pooled over every FOV."""
    pooled = np.concatenate([image.ravel()[::7] for image in images])  # stride keeps it cheap
    vmin, vmax = (float(v) for v in np.percentile(pooled, [low, high]))
    if vmax <= vmin:
        vmax = vmin + 1.0
    near_ceiling = 65000
    saturated = int(np.count_nonzero(pooled >= near_ceiling))
    return {
        "mode": "shared", "vmin": vmin, "vmax": vmax, "percentiles": [low, high],
        "pooled_min": float(pooled.min()), "pooled_max": float(pooled.max()),
        "near_ceiling_threshold": near_ceiling, "pixels_near_ceiling": saturated,
        "fraction_near_ceiling": float(saturated / pooled.size),
        "n_fovs_pooled": len(images),
    }


def auto_display_range(image: np.ndarray, low: float, high: float) -> dict[str, Any]:
    """Per-image percentile stretch. Presentation only, never for comparison.

    Percentiles are permutation invariant, so this is computed on the unoriented
    array. That is what lets every limit be known -- and checked -- before any
    pixel is written.
    """
    vmin, vmax = (float(v) for v in np.percentile(image, [low, high]))
    if vmax <= vmin:
        vmax = vmin + 1.0
    return {"mode": "auto", "vmin": vmin, "vmax": vmax, "percentiles": [low, high]}


def check_shared_ranges(plan: list[dict[str, Any]], ranges: dict[str, dict[str, Any]]) -> list[str]:
    """Verify every shared-mode panel got one range per channel. Raises if not.

    Reads the limits back off each panel's own `Normalize`, which is the object
    that will do the mapping, rather than off the dict the limits came from. The
    earlier version compared `ranges[channel]` against itself once per FOV and
    so could not fail; `test_range_check_can_fail` drives mismatched limits
    through this function and asserts it raises.
    """
    lines = []
    for channel in sorted({row["channel"] for row in plan}):
        shared = [r for r in plan if r["channel"] == channel and r["contrast_mode"] == "shared"]
        if not shared:
            continue
        applied = {(round(r["norm"].vmin, 6), round(r["norm"].vmax, 6)) for r in shared}
        if len(applied) != 1:
            raise AssertionError(
                f"{channel}: shared-mode panels carry {len(applied)} different display ranges "
                f"{sorted(applied)}. Cross-arm comparison would be void."
            )
        got = applied.pop()
        expected = (round(ranges[channel]["vmin"], 6), round(ranges[channel]["vmax"], 6))
        if got != expected:
            raise AssertionError(
                f"{channel}: shared panels use {got} but the pooled range is {expected}"
            )
        lines.append(
            f"  {channel:<12} {len(shared):2d} shared panel(s), all at "
            f"vmin {got[0]:.1f} vmax {got[1]:.1f}, equal to the pooled range"
        )
    return lines


# --------------------------------------------------------------------------
# Extent
# --------------------------------------------------------------------------


def measure_extent(
    oriented_brightfield: np.ndarray, pixel_size_um: float, step: int = 4
) -> dict[str, Any]:
    """Measure the embryo's bounding box and how close it runs to the frame edge."""
    try:
        mask, _ = _orient.segment_embryo(oriented_brightfield[::step, ::step])
    except (ValueError, IndexError) as exc:
        return {"ok": False, "reason": str(exc)}
    rows, cols = np.nonzero(mask)
    if rows.size == 0:
        return {"ok": False, "reason": "empty mask"}
    height, width = mask.shape
    gaps = {
        "top": int(rows.min()) * step, "bottom": int(height - 1 - rows.max()) * step,
        "left": int(cols.min()) * step, "right": int(width - 1 - cols.max()) * step,
    }
    # How wide the mask still is at each extreme. A gap threshold alone is a
    # brittle test: changing the segmentation moved tbxta/Pos0's bottom gap from
    # 36 to 80 px and flipped the verdict, while the mask was 592 to 1036 px wide
    # at that row either way. A body that stops abruptly while still that wide is
    # truncated; one that tapers to nothing before the edge is a real tip. The
    # width is the evidence, so it decides.
    extent_at_edge = {
        "top": int(mask[int(rows.min())].sum()) * step,
        "bottom": int(mask[int(rows.max())].sum()) * step,
        "left": int(mask[:, int(cols.min())].sum()) * step,
        "right": int(mask[:, int(cols.max())].sum()) * step,
    }
    near = {edge: gap <= 120 for edge, gap in gaps.items()}
    truncated = sorted(
        edge for edge in gaps
        if near[edge] and extent_at_edge[edge] >= 0.10 * (width if edge in ("top", "bottom") else height) * step
    )
    span_rows = (int(rows.max()) - int(rows.min())) * step
    span_cols = (int(cols.max()) - int(cols.min())) * step
    usable = pixel_size_um and np.isfinite(pixel_size_um)
    return {
        "ok": True, "gap_px": gaps,
        "width_at_extreme_px": extent_at_edge,
        "clipped_edges": truncated,
        "bbox_px": (span_cols, span_rows),
        "bbox_mm": (span_cols * pixel_size_um / 1000.0, span_rows * pixel_size_um / 1000.0)
        if usable else None,
    }


# --------------------------------------------------------------------------
# Stitching
# --------------------------------------------------------------------------


def normalised_cross_correlation(first: np.ndarray, second: np.ndarray) -> float:
    a = first.astype(np.float64) - first.mean()
    b = second.astype(np.float64) - second.mean()
    denominator = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / denominator) if denominator > 0 else 0.0


def find_stitch_offset(
    top_candidate: np.ndarray,
    bottom_candidate: np.ndarray,
    search_rows: tuple[int, int] = (600, 1000),
    search_cols: int = 40,
) -> dict[str, Any]:
    """Measure the tile offset from the pixels: direction and magnitude.

    Returns the shift mapping the second image into the first, so the tiles agree
    where `second[i, j] == first[i + dy, j + dx]` and the first image is the
    upper tile.

    Both directions are tested, because getting this backwards produces a
    plausible-looking composite of an embryo that does not exist. `search_cols`
    is wide on purpose: an earlier version capped it at 8 px and so could not
    have ruled out a candidate at dx = -16.

    Nulls at deliberately wrong offsets come back too, so a caller can see the
    peak against the floor rather than trusting a bare number. The peak here
    tops out near 0.82 rather than 0.95 because the two positions sample
    different z ranges -- same tissue, different optical sections -- so a low
    value is not evidence against the alignment.
    """
    height, width = top_candidate.shape
    lo, hi = search_rows

    def score(upper: np.ndarray, lower: np.ndarray, dy: int, dx: int, step: int = 1) -> float:
        if dx >= 0:
            block_a = upper[dy:height:step, dx:width:step]
            block_b = lower[0 : height - dy : step, 0 : width - dx : step]
        else:
            block_a = upper[dy:height:step, 0 : width + dx : step]
            block_b = lower[0 : height - dy : step, -dx:width:step]
        rows = min(block_a.shape[0], block_b.shape[0])
        cols = min(block_a.shape[1], block_b.shape[1])
        if rows < 32 or cols < 32:
            return -2.0
        return normalised_cross_correlation(block_a[:rows, :cols], block_b[:rows, :cols])

    candidates = []
    for name, upper, lower in (
        ("first_on_top", top_candidate, bottom_candidate),
        ("second_on_top", bottom_candidate, top_candidate),
    ):
        best = (0, 0, -2.0)
        for dy in range(lo, hi, 2):
            for dx in range(-search_cols, search_cols + 1, 2):
                value = score(upper, lower, dy, dx, step=3)
                if value > best[2]:
                    best = (dy, dx, value)
        for dy in range(max(lo, best[0] - 3), best[0] + 4):
            for dx in range(best[1] - 3, best[1] + 4):
                value = score(upper, lower, dy, dx, step=1)
                if value > best[2]:
                    best = (dy, dx, value)
        candidates.append({"direction": name, "dy": best[0], "dx": best[1], "ncc": best[2]})

    candidates.sort(key=lambda c: -c["ncc"])
    winner, runner_up = candidates[0], candidates[1]
    upper, lower = (
        (top_candidate, bottom_candidate)
        if winner["direction"] == "first_on_top"
        else (bottom_candidate, top_candidate)
    )
    nulls = [
        round(score(upper, lower, wrong, winner["dx"], step=2), 4)
        for wrong in (winner["dy"] - 300, winner["dy"] + 300, lo // 2)
        if 0 < wrong < height - 64
    ]
    return {
        "dy": winner["dy"], "dx": winner["dx"], "ncc": winner["ncc"],
        "direction": winner["direction"], "reverse_ncc": runner_up["ncc"],
        "null_ncc": nulls,
        "overlap_rows": top_candidate.shape[0] - winner["dy"],
        "stitched_rows": top_candidate.shape[0] + winner["dy"],
    }


def stitch_pair(upper: np.ndarray, lower: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Blend two tiles into one canvas, feathering linearly across the overlap.

    `lower[i, j]` sits at canvas `(i + dy, j + dx)`. Weights accumulate into a
    denominator, so a pixel only one tile covers keeps its own value. The canvas
    is then cropped to the column span both tiles reach, which removes the |dx|
    columns that would otherwise render as black strips.
    """
    height, width = upper.shape
    canvas_rows = height + dy
    canvas_cols = width + abs(dx)
    col_upper = max(0, -dx)
    col_lower = max(0, dx)

    total = np.zeros((canvas_rows, canvas_cols), dtype=np.float64)
    weight = np.zeros((canvas_rows, canvas_cols), dtype=np.float64)

    ramp_upper = np.ones(height, dtype=np.float64)
    ramp_lower = np.ones(height, dtype=np.float64)
    overlap = height - dy
    if overlap > 1:
        fade = np.linspace(1.0, 0.0, overlap)
        ramp_upper[dy:] = fade
        ramp_lower[:overlap] = 1.0 - fade

    total[0:height, col_upper : col_upper + width] += upper * ramp_upper[:, None]
    weight[0:height, col_upper : col_upper + width] += ramp_upper[:, None]
    total[dy : dy + height, col_lower : col_lower + width] += lower * ramp_lower[:, None]
    weight[dy : dy + height, col_lower : col_lower + width] += ramp_lower[:, None]

    blended = (total / np.maximum(weight, 1e-9)).astype(upper.dtype)
    start = max(col_upper, col_lower)
    stop = min(col_upper + width, col_lower + width)
    return blended[:, start:stop]


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------


def save_panel(image: np.ndarray, norm: Normalize, cmap: Any, path: Path) -> tuple[int, int]:
    """Write one standalone panel: image pixels only, at native resolution.

    The normalisation is applied through `norm` explicitly rather than by handing
    vmin/vmax to `imsave`, so the object that mapped the pixels is the same
    object `check_shared_ranges` read its limits from.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    rgba = cmap(norm(image.astype(np.float32)))
    plt.imsave(path, rgba, origin="upper", format="png")
    return image.shape[1], image.shape[0]


def render_composite(
    entry: dict[str, Any],
    grid: dict[tuple[str, str], dict[str, Any]],
    metadata: dict[str, Any],
    out_path: Path,
    projections: tuple[str, ...] | list[str] = PROJECTIONS,
) -> Path:
    """Render the contact sheet: one row per projection x (BF, GFP shared, GFP auto).

    `projections` is the set the run actually produced, not the module constant.
    Iterating the constant made `--no-edf` raise `KeyError: ('edf_all',
    'gfp_shared')`: the flag suppressed the EDF cells and the sheet asked for them
    anyway, so the flag could not be used at all.

    Deliberately lean. Everything needed to interpret a panel is on it -- channel,
    exposure, plane count and window, display range, contrast mode -- and every
    caveat lives in README.md instead.
    """
    columns = [
        ("brightfield", "shared", "BRIGHTFIELD"),
        ("gfp", "shared", "GFP  ·  SHARED range"),
        ("gfp", "auto", "GFP  ·  AUTO contrast"),
    ]
    sample = grid[(projections[0], "brightfield_shared")]["image"]
    aspect = sample.shape[0] / sample.shape[1]
    cell_width = 5.0
    panel_height = cell_width * aspect
    suptitle_band, title_band, footer_band = 0.95, 0.78, 0.42
    rows = len(projections)
    figure_height = suptitle_band + rows * (title_band + panel_height) + footer_band

    figure, axes = plt.subplots(
        rows, len(columns), figsize=(len(columns) * cell_width + 0.8, figure_height),
        facecolor="white", squeeze=False,
    )
    figure.subplots_adjust(
        left=0.008, right=0.992,
        top=1 - (suptitle_band + title_band) / figure_height,
        bottom=footer_band / figure_height,
        hspace=title_band / panel_height, wspace=0.03,
    )

    for row_index, projection in enumerate(projections):
        for col_index, (channel, contrast, header) in enumerate(columns):
            axis = axes[row_index, col_index]
            cell = grid[(projection, f"{channel}_{contrast}")]
            norm = cell["norm"]
            axis.imshow(
                cell["image"], cmap=cmap_for(channel), norm=norm, interpolation="nearest"
            )
            # The cell names its own projection, which is not always the row's:
            # the EDF row's brightfield cell holds a MIP, because EDF is not
            # produced for brightfield.
            actual = cell.get("projection", projection)
            # Say when a panel clips against its range. The shared range comes from
            # the focus-selected window, so an all-planes panel carrying a
            # contaminated plane saturates to white -- which is true, and looks
            # like a broken render unless the figure says how much is clipped.
            clip_text = ""
            if cell["clipped_high"] > 0.02:
                clip_text = f"   ·   {cell['clipped_high']:.0%} of pixels above vmax"
            axis.set_title(
                f"{header}  ·  {PROJECTION_LABEL[actual]}\n"
                f"{cell['plane_text']}  ·  {cell['exposure_text']}\n"
                f"{norm.vmin:.0f}–{norm.vmax:.0f}{clip_text}",
                fontsize=9.5,
            )
            axis.set_xticks([])
            axis.set_yticks([])
            for spine in axis.spines.values():
                spine.set_edgecolor("#222222")
                spine.set_linewidth(1.6)

            tag, colour = (
                ("AUTO — not for arm comparison", "#b8860b")
                if contrast == "auto"
                else ("SHARED", "#111111")
            )
            # Keep the tag short: the long form overflowed the panel width.
            if actual.startswith("edf"):
                tag = f"{tag}  ·  EDF"
            elif projection.startswith("edf"):
                tag = f"{tag}  ·  MIP, no EDF for BF"
            elif actual == "mip_all":
                tag = f"{tag}  ·  ALL PLANES"
            axis.text(
                0.015, 0.985, tag, transform=axis.transAxes, fontsize=9.5, fontweight="bold",
                color="white", va="top", ha="left",
                bbox=dict(boxstyle="square,pad=0.3", facecolor=colour, edgecolor="none", alpha=0.9),
            )

    key_axis = axes[0, 0]
    plate = dict(boxstyle="square,pad=0.25", facecolor="#111111", edgecolor="none", alpha=0.85)
    key_axis.annotate("", xy=(0.28, 0.075), xytext=(0.58, 0.075), xycoords="axes fraction",
                      arrowprops=dict(arrowstyle="-|>", lw=2.6, color="#3ddc5b"))
    key_axis.text(0.595, 0.075, "ANTERIOR", transform=key_axis.transAxes, color="#3ddc5b",
                  fontsize=10, fontweight="bold", va="center", ha="left", bbox=plate)
    key_axis.annotate("", xy=(0.075, 0.58), xytext=(0.075, 0.28), xycoords="axes fraction",
                      arrowprops=dict(arrowstyle="-|>", lw=2.6, color="#c9a0ff"))
    key_axis.text(0.10, 0.43, "DORSAL", transform=key_axis.transAxes, color="#c9a0ff",
                  fontsize=10, fontweight="bold", va="center", ha="left", rotation=90, bbox=plate)

    stitch_text = "  ·  STITCHED from 2 stage positions" if metadata.get("stitched") else ""
    figure.suptitle(
        f"{metadata['label']}   ·   {metadata['role']}{stitch_text}\n"
        f"head left, tail right, dorsal up   ·   rot90_k={entry['rot90_k']} "
        f"flip_lr={entry['flip_lr']} flip_ud={entry['flip_ud']}   ·   "
        f"{sample.shape[1]} w x {sample.shape[0]} h px\n"
        f"{metadata['window_text']}",
        fontsize=11.5, fontweight="bold", y=1 - 0.08 / figure_height, va="top",
    )
    figure.text(
        0.008, 0.08 / figure_height,
        "Caveats, plane selection, orientation provenance and contrast rules: qc/README.md   ·   "
        "no scale bar (see README)   ·   AUTO, EDF, all-planes and stitched panels are display only",
        fontsize=8.5, color="#333333", va="bottom",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out_path, dpi=105)
    plt.close(figure)
    return out_path


# --------------------------------------------------------------------------
# Index and README
# --------------------------------------------------------------------------

PANEL_COLUMNS = [
    "filename", "arm", "role", "embryo", "position", "channel", "projection",
    "contrast_mode", "n_planes_projected", "plane_indices", "depth_um",
    "planes_dropped", "vmin", "vmax", "rot90_k", "flip_lr", "flip_ud",
    "fine_angle_applied", "exposure_ms", "width_px", "height_px", "stitched",
    "measurement_valid", "caption_hint",
]


def write_panel_index(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=PANEL_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_readme(
    path: Path,
    ranges: dict[str, dict[str, Any]],
    auto_percentiles: list[float],
    windows: dict[str, dict[str, Any]],
    sidecar: dict[str, Any],
    batch_caveats: list[str],
    stitch: dict[str, Any] | None,
    edf_window: int | None,
    extents: dict[str, dict[str, Any]],
    background_check: dict[str, Any],
    range_check_lines: list[str],
) -> Path:
    """Write qc/README.md: every caveat, keyed by FOV, generated from the run."""
    lines: list[str] = []
    add = lines.append

    add("# Wet-lab validation QC — how to read these images")
    add("")
    add("Generated by `scripts/wetlab_validation/05_qc_render.py`. Every caveat lives here so the")
    add("figures can stay legible; the panels carry only what you need to interpret them.")
    add("")

    add("## Plane selection — read this first")
    add("")
    add("The randomseed stack's first planes are focused on the dish, not the embryo, and are")
    add("near-saturated. An earlier version of this script took the first N planes as its")
    add("comparison projection, pulled those planes in, and the maximum projection carried their")
    add("background across the whole frame. The rendered cross-arm offset was **+3410 counts, 34%")
    add("of the display span** — which reads as \"the design arm is much brighter and hazier\". It")
    add("was one bad plane. On in-focus planes the arms agree to about 1%.")
    add("")
    add("The window is now chosen per FOV by measurement: planes whose off-embryo background")
    add(f"exceeds their stack's median by more than {background_check['threshold']}x are dropped,")
    add("the longest clean run is kept, every FOV uses the same plane count, and each window is")
    add("centred on that FOV's own sharpest plane.")
    add("")
    edf_column = " EDF planes |" if edf_window else ""
    add(f"| FOV | planes | dropped (background ratio) | MIP window used |{edf_column}")
    add("|---|---|---|---|" + ("---|" if edf_window else ""))
    for key in sorted(windows):
        info = windows[key]
        dropped = (
            ", ".join(f"{i} ({info['ratios'][i]:.2f}x)" for i in info["flagged"])
            if info["flagged"] else "none"
        )
        edf_cell = (
            f" {info['edf_planes'][0]}–{info['edf_planes'][-1]} "
            f"({len(info['edf_planes'])} planes, {info['edf_depth_um']:g} um) |"
            if edf_window else ""
        )
        add(f"| `{key}` | {info['n_planes']} | {dropped} | "
            f"{info['window'][0]}–{info['window'][-1]} ({len(info['window'])} planes, "
            f"{info['depth_um']:g} um) |{edf_cell}")
    add("")
    if edf_window:
        add("**EDF uses a wider plane set than the MIP, on purpose.** It takes the whole clean run,")
        add("not the matched count. The matched count exists to equalise plane counts between arms")
        add("for the cross-arm MIP, and EDF compares nothing — it is GFP display only — so it keeps")
        add("the clean depth that an extended-depth projection exists to use.")
        add("")
        add("An earlier version instead ran EDF over **every** plane, contamination included. Dish")
        add("debris is genuinely sharp, so the focus argmax preferred plane 0 and **99.9% of that")
        add("panel came from plane 0 alone**. It clipped 29.80% of its pixels against the shared")
        add("range, where the all-planes MIP clips 29.88% and the focus-window MIP clips 0.02%: the")
        add("panel was labelled EDF and was in effect the one plane the filter had already rejected.")
        add("Restricted to the clean planes it clips 0.02% and draws about 10% of the frame from each")
        add("of its 13 planes. `test_edf_selection` plants a sharp, dish-bright plane next to")
        add("in-focus planes and fails if either the plane set or the output pixels include it.")
        add("")
    add(f"Residual off-embryo GFP background after selection, which is what the fix has to")
    add(f"achieve:")
    add("")
    for key, value in sorted(background_check["per_fov"].items()):
        add(f"- `{key}`: {value:.0f} counts")
    add(f"")
    add(f"Spread across FOVs **{background_check['spread']:.0f} counts = "
        f"{background_check['fraction']:.1%} of the GFP display span**, against a "
        f"{MAX_BACKGROUND_OFFSET_FRACTION:.0%} limit. The run fails if it exceeds that.")
    add("")
    add("`mip_all` keeps every plane, contamination included. It is the raw record and is marked")
    add("`measurement_valid=False`: use `mip_matched_focus` to compare arms.")
    add("")

    add("## Contrast modes — read this before comparing arms")
    add("")
    add("| suffix | how the range is set | valid for |")
    add("|---|---|---|")
    add(f"| `_shared` | one range across all {ranges['gfp']['n_fovs_pooled']} FOVs, "
        f"pooled p{ranges['gfp']['percentiles'][0]}/p{ranges['gfp']['percentiles'][1]} "
        "| **comparing arms**, and presentation |")
    add(f"| `_auto` | per-image stretch, p{auto_percentiles[0]}/p{auto_percentiles[1]} "
        "| **presentation only** |")
    add("")
    for channel, limits in ranges.items():
        add(f"- **{channel} shared**: vmin `{limits['vmin']:.0f}`, vmax `{limits['vmax']:.0f}` "
            f"(pooled min {limits['pooled_min']:.0f}, max {limits['pooled_max']:.0f}, "
            f"{limits['fraction_near_ceiling']:.2%} of sampled pixels at or above "
            f"{limits['near_ceiling_threshold']})")
    add("")
    add("Verified, not asserted:")
    add("")
    for line in range_check_lines:
        add(f"- {line.strip()}")
    add("")
    add("Each panel maps through its own `Normalize` and the check reads the limits back off that")
    add("object before any PNG is written. An earlier version compared the shared dict against")
    add("itself once per FOV: it asked whether a constant was constant and passed even when the")
    add("panels were driven with three different ranges.")
    add("")
    add("**Do not put two `_auto` panels side by side and draw a conclusion.** Per-image")
    add("autoscaling divides each image by its own brightness, so it pulls the design arm toward")
    add("the positive control. There is also no negative control in this batch, so there is no")
    add("measured GFP floor: no absolute statement about randomseed GFP is supportable.")
    add("")

    add("## Projection variants")
    add("")
    add("| suffix | what it is | valid for |")
    add("|---|---|---|")
    add("| `mip_matched_focus` | MIP over the focus-selected clean window, equal count across "
        "arms | **comparing arms** |")
    add("| `mip_all` | MIP over every plane, contamination included | raw record only |")
    if edf_window:
        add(f"| `edf_clean` | per pixel, whichever **clean** plane has the highest local variance "
            f"in a {edf_window}x{edf_window} window, index map median-filtered | **GFP only, "
            "display only** |")
    add("")
    add("Depth spanned by N planes at step s is (N-1)s, not Ns: 11 planes at 20 um span 200 um.")
    add("Every caption in an earlier version was one z-step too large.")
    add("")
    if edf_window:
        add("**There is no brightfield EDF, and the reason has changed.** It used to rest on a")
        add("measurement: one 60x60 window inside the tail spanning a **3.9x** brightness ratio")
        add("across z, with plane 0 the sharpest plane there. Both numbers were taken over all")
        add("planes, so both were the contamination talking, and that justification is withdrawn.")
        add("Measured over the clean planes instead, 90 such windows span **1.05x** at the median")
        add("and **1.64x** at worst, and the brightfield plane choice is no more scattered than the")
        add("GFP one — 13 distinct planes each, the same 11-plane spread from p5 to p95. Nothing")
        add("measured here argues against a brightfield EDF.")
        add("")
        add("It stays absent because nothing needs it. GFP carries the comparison, the brightfield")
        add("MIP is the established brightfield panel, and this change did not evaluate a")
        add("brightfield EDF, so it does not add one. The EDF row of each composite shows the")
        add("brightfield MIP, labelled as a MIP. The GFP EDF is sound because out-of-focus")
        add("fluorescence blurs rather than inverting, though a few isolated dark pixels survive in")
        add("flat background where the variance argmax is still noise.")
        add("")

    add("## Pixel size, and why there is still no scale bar")
    add("")
    if stitch:
        add("The metadata's `pixel_size_um = 0.14` is stale. The tile geometry measures it: the two")
        add(f"tbxta stage positions differ by {stitch['stage_dy_um']:.1f} um in Y and by")
        add(f"`{stitch['dy']}` px in the images, giving **{stitch['pixel_size_um']:.4f} um/px**, "
            "measured, not metadata.")
        add(f"Against a {SENSOR_PITCH_UM} um sensor pitch that implies about "
            f"{SENSOR_PITCH_UM / stitch['pixel_size_um']:.1f}x magnification, but the sensor pitch")
        add("is an assumption, so treat the magnification as indicative and the um/px as measured.")
        add("")
        add(f"One field of view is therefore about "
            f"{stitch['tile_width_px'] * stitch['pixel_size_um'] / 1000:.2f} x "
            f"{stitch['tile_height_px'] * stitch['pixel_size_um'] / 1000:.2f} mm.")
    else:
        add("The metadata's `pixel_size_um = 0.14` is stale and no stitch ran, so there is no")
        add("measured replacement in this run.")
    add("")
    add("**No scale bar is drawn on any panel** until the wet lab confirms the objective.")
    add("")

    if stitch:
        add("## Stitched tbxta panels")
        add("")
        add(f"- row offset `dy = {stitch['dy']}` px, lateral `dx = {stitch['dx']}` px")
        add(f"- **{stitch['upper']} is the upper tile**, {stitch['lower']} the lower")
        add(f"- NCC at that offset **{stitch['ncc']:.4f}**; the opposite direction reaches only "
            f"{stitch['reverse_ncc']:.4f}, and deliberately wrong offsets give {stitch['null_ncc']}")
        add(f"- overlap {stitch['overlap_rows']} rows; canvas {stitch['stitched_rows']} x "
            f"{stitch['stitched_cols']} px before orientation")
        add(f"- cross-check: stage dY {stitch['stage_dy_um']:.1f} um / {stitch['dy']} px = "
            f"{stitch['pixel_size_um']:.4f} um/px")
        add("- blend: linear feather across the full overlap, weights accumulated into a")
        add("  denominator so a pixel covered by one tile only keeps its own value")
        add("")
        add("The NCC peaks near 0.82 rather than above 0.95 because the two positions sample")
        add("**different z ranges** — Pos0 spans -177.4 to +22.6 um, Pos1 -91.4 to +108.6 um — so")
        add("their projections are different optical slabs of the same specimen. A value in that")
        add("range is expected here and is not evidence against the alignment. What rules out an")
        add("alternative is the shape of the peak, not its height: it is single and unimodal, the")
        add("opposite direction sits at the noise floor, and the search sweeps dx over +/-40 px.")
        add("")
        add("**Display only.** The overlap is double-counted and the blended pixels are")
        add("interpolated between two tiles, so nothing in a stitched panel may be measured.")
        add("")

    add("## Embryo extent and frame clipping — measured, per FOV")
    add("")
    add("Edges are named **in the oriented frame** (head left, tail right). The per-FOV notes")
    add("below name the same clipping in the *as-acquired* frame, so one cut edge reads as")
    add("`bottom` there and `left` here — a different frame, not a contradiction.")
    add("")
    add("An edge counts as truncating when the mask both approaches it and is still substantially")
    add("wide there. A body that stops abruptly while hundreds of px wide is cut; one that tapers to")
    add("nothing before the edge is a real tip. A clearance threshold on its own was too brittle:")
    add("changing the segmentation moved tbxta/Pos0's bottom clearance from 36 to 80 px and flipped")
    add("the verdict, while the mask was 592 to 1036 px wide at that row either way. The width is")
    add("the evidence, so it decides.")
    add("")
    add("| frame | bounding box | clearance (px) | mask width at each extreme (px) | truncated |")
    add("|---|---|---|---|---|")
    for key in sorted(extents):
        info = extents[key]
        if not info.get("ok"):
            add(f"| `{key}` | not measured ({info.get('reason')}) | — | — | — |")
            continue
        box = (
            f"{info['bbox_mm'][0]:.2f} x {info['bbox_mm'][1]:.2f} mm"
            if info["bbox_mm"] else f"{info['bbox_px'][0]} x {info['bbox_px'][1]} px"
        )
        clipped = ", ".join(info["clipped_edges"]) if info["clipped_edges"] else "**no**"
        add(f"| `{key}` | {box} | `{info['gap_px']}` | `{info['width_at_extreme_px']}` | {clipped} |")
    add("")
    add("The bounding box understates the body length of a curled embryo, and on tbxta/Pos0 the")
    add("brightfield mask is also missing the yolk interior (see the segmentation note below), so")
    add("read that row's box as a lower bound.")
    add("")
    if stitch:
        add("Each tbxta position on its own is truncated, on complementary edges — which is what the")
        add("stitch geometry predicts and an independent corroboration of the offset. Measured on the")
        add("stitched mask, Pos0's rows hold 73% of the embryo and Pos1's hold 92%, so neither tile")
        add("sees all of it. **The stitched frame is not truncated**: the whole embryo fits once the")
        add("two tiles are joined.")
        add("")
        add("### Segmentation note: the yolk interior on tbxta/Pos0")
        add("")
        add("`04_orient.segment_embryo` thresholds `|projection - median|`, and that yolk images as")
        add("bright granular tissue sitting near the field median, so the test fails across it. The")
        add("yolk arrives as a notch open to the frame edge, which `binary_fill_holes` cannot close.")
        add("Measured: a 40-px disk at the hand-located yolk centre is **0%** inside the mask, while")
        add("the same disk at the returned `find_yolk` centre is 100% inside it — the disk sits on")
        add("trunk tissue. Reported by the quantify stage and reproduced here.")
        add("")
        add("How much this costs depends on the projection: the mask covers 11.3% of that frame on a")
        add("mean projection and 14.7% on the median projection this pipeline uses, against 19.0%")
        add("expected from the stitched mask. So the median projection recovers about a third of the")
        add("loss and about 23% of the in-frame embryo is still missing.")
        add("")
        add("**Not fixed here, deliberately.** A convex-hull envelope with texture add-back does seal")
        add("that yolk (77% of the disk recovered, mask 18.1% against the 19.0% target) but it")
        add("inflates randomseed from 24.5% to 31.7% of the frame, toward the 37% at which the")
        add("quantify stage measured mounting debris merging into the embryo. Closing-based envelopes")
        add("at radius 20 and 40 leave the yolk at 0%. There is no setting that fixes one FOV without")
        add("degrading the other, and nothing this stage produces depends on it: the orientation")
        add("transforms are identical under either mask, and the extent table above now uses a test")
        add("that does not flip between them.")
        add("")
        add("`06_quantify.embryo_region` **does** seal the yolk, and should: its background region")
        add("must exclude the autofluorescing yolk, so a yolk left outside the embryo mask would")
        add("contaminate every background-subtracted number. The two definitions differ on purpose —")
        add("orientation wants a tight, debris-free boundary for axis-finding; quantification wants")
        add("the whole animal.")
        add("")

    add("## Batch caveats")
    add("")
    for caveat in batch_caveats:
        add(f"- {caveat}")
    add("")
    add("On the stage question the extents above are the only measurement available and they do")
    add("not settle it. A bounding box is not an arc length, and the tbxta embryo is the more")
    add("curled of the two, so equal boxes do not imply equal body length.")
    add("")

    add("## Per-FOV notes")
    add("")
    for key in sorted(sidecar):
        entry = sidecar[key]
        grades = entry.get("confidence_per_axis", {})
        add(f"### `{key}`")
        add("")
        add(f"- role: {ROLE_OF_ARM.get(entry.get('arm', ''), UNKNOWN_ROLE)}")
        add(f"- orientation: `rot90_k={entry.get('rot90_k')}` "
            f"`flip_lr={entry.get('flip_lr')}` `flip_ud={entry.get('flip_ud')}`; "
            f"residual `fine_angle_deg={entry.get('fine_angle_deg')}` recorded, not applied")
        add(f"- provenance: source `{entry.get('source')}`, review `{entry.get('review')}`, "
            f"reviewed_by `{entry.get('reviewed_by')}`, "
            f"**human_confirmed `{bool(entry.get('human_confirmed'))}`**")
        add(f"- heuristic grade: anterior-posterior {grades.get('anterior_posterior', '?').upper()}, "
            f"dorsal-ventral {grades.get('dorsal_ventral', '?').upper()}")
        if grades.get("dorsal_ventral") == "low" and not entry.get("human_confirmed"):
            add("- **dorsal side unconfirmed**: the dorsoventral heuristic scored below its own")
            add("  threshold, so which way is up rests on an agent reading somite striation and")
            add("  yolk position off the brightfield. No person has checked it.")
        for note in entry.get("notes", []):
            add(f"- {note}")
        add("")

    add("## panel_index.csv")
    add("")
    add("One row per panel. Columns worth knowing:")
    add("")
    add("- `contrast_mode` — `shared` or `auto`; see the table above")
    add("- `projection` — " + ("`mip_matched_focus`, `mip_all` or `edf_clean`" if edf_window
                               else "`mip_matched_focus` or `mip_all`; this run skipped EDF"))
    add("- `plane_indices` / `planes_dropped` — which planes went into this panel and which the")
    add("  contamination filter removed. A stitched panel names one range per tile, and for EDF")
    add("  those ranges differ: each tile draws from its own clean run.")
    add("- panels named `*_edf_all_*` are from before EDF honoured the contamination filter. They")
    add("  are stale, they are listed as orphans on stdout, and this script never deletes them.")
    add("- `measurement_valid` — `True` only for shared-range `mip_matched_focus` panels of an")
    add("  unstitched FOV. Anything else is for looking at, not for measuring or comparing arms.")
    add("- `caption_hint` — a ready sentence for a slide caption")
    add("")
    add("**`panel_index.csv` is authoritative.** A PNG in `panels/` with no row here is stale.")
    add("The render script never deletes files; it names orphans on stdout instead.")
    add("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------
# Self tests
# --------------------------------------------------------------------------


def test_green_lut_monotonic() -> list[str]:
    """Assert the GFP ramp never decreases in luminance."""
    samples = GFP_CMAP(np.linspace(0.0, 1.0, 256))[:, :3]
    luminance = relative_luminance(samples)
    worst = float(np.diff(luminance).min())
    if worst < -1e-9:
        raise AssertionError(f"green LUT not monotonic in luminance: worst step {worst:+.6f}")
    return [
        f"  luminance rises {luminance[0]:.4f} -> {luminance[-1]:.4f} over 256 steps",
        f"  smallest step {worst:+.2e} (must be >= 0), monotonic OK",
    ]


def test_range_check_can_fail() -> list[str]:
    """Assert `check_shared_ranges` rejects panels driven with different limits.

    This is the test the earlier version of the check would have failed. It
    passed a constant to itself, so no input could make it complain.
    """
    ranges = {"gfp": {"vmin": 10.0, "vmax": 20.0}}
    good = [
        {"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(10.0, 20.0)},
        {"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(10.0, 20.0)},
    ]
    check_shared_ranges(good, ranges)

    mismatched = [
        {"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(10.0, 20.0)},
        {"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(100.0, 150.0)},
        {"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(200.0, 250.0)},
    ]
    try:
        check_shared_ranges(mismatched, ranges)
    except AssertionError as exc:
        first = str(exc).splitlines()[0]
    else:
        raise AssertionError("check_shared_ranges accepted three different ranges; it cannot fail")

    drifted = [{"channel": "gfp", "contrast_mode": "shared", "norm": Normalize(11.0, 20.0)}]
    try:
        check_shared_ranges(drifted, ranges)
    except AssertionError:
        pass
    else:
        raise AssertionError("check_shared_ranges accepted limits that differ from the pooled range")

    return [
        "  matching limits accepted",
        f"  three different ranges rejected: {first}",
        "  limits that drift from the pooled range rejected",
    ]


def test_plane_selection() -> list[str]:
    """Assert the contamination filter and window choice behave on planted data."""
    profile = {
        "n_planes": 16,
        "background": [10766, 7195, 6296, 6018] + [5890] * 12,
        "focus": [740505, 368812, 268554, 244797] + [236000 + i for i in range(12)],
        "median_background": 5890.0,
    }
    flags = flag_contaminated(profile, 1.05)
    if flags["flagged"] != [0, 1, 2]:
        raise AssertionError(f"expected planes 0,1,2 flagged, got {flags['flagged']}")
    run = longest_contiguous_run(flags["clean"])
    if run[0] != 3 or run[-1] != 15:
        raise AssertionError(f"clean run should be 3..15, got {run[0]}..{run[-1]}")
    window = choose_window(run, profile["focus"], 10)
    if len(window) != 10 or window[0] < 3:
        raise AssertionError(f"window {window} is not 10 clean planes")

    clean_profile = {**profile, "background": [5925] * 11, "median_background": 5925.0,
                     "n_planes": 11, "focus": [200 + i for i in range(11)]}
    if flag_contaminated(clean_profile, 1.05)["flagged"]:
        raise AssertionError("a stack with a flat background must have nothing flagged; a "
                             "MAD-based score would flag it because the MAD is 0")
    return [
        f"  planted randomseed profile: flagged {flags['flagged']}, "
        f"ratios {[flags['ratios'][i] for i in range(4)]}",
        f"  clean run {run[0]}..{run[-1]}, window {window[0]}..{window[-1]} ({len(window)} planes)",
        "  flat-background stack flags nothing (a MAD z-score would flag all of it)",
    ]


def test_depth_arithmetic() -> list[str]:
    """Assert N planes at step s span (N-1)s."""
    cases = [(11, 20.0, 200.0), (16, 20.0, 300.0), (1, 20.0, 0.0), (10, 20.0, 180.0)]
    for planes, step, expected in cases:
        got = depth_um(planes, step)
        if got != expected:
            raise AssertionError(f"{planes} planes at {step} um: got {got}, expected {expected}")
    return [f"  {p} planes x {s:g} um = {e:g} um" for p, s, e in cases]


def test_stitch_recovers_known_shift() -> list[str]:
    """Assert the offset search recovers a planted shift, in the right direction."""
    rng = np.random.default_rng(7)
    true_dy, true_dx = 770, -5
    tile_rows, tile_cols = 2048, 700
    scene = rng.normal(1000, 200, size=(true_dy + tile_rows + 32, tile_cols + 64)).astype(np.float32)
    scene = uniform_filter(scene, 9)
    upper = scene[0:tile_rows, 32 : 32 + tile_cols]
    lower = scene[true_dy : true_dy + tile_rows, 32 + true_dx : 32 + true_dx + tile_cols]

    found = find_stitch_offset(upper, lower)
    if (found["dy"], found["dx"]) != (true_dy, true_dx):
        raise AssertionError(
            f"search returned dy={found['dy']} dx={found['dx']}, planted {true_dy}/{true_dx}"
        )
    if found["direction"] != "first_on_top":
        raise AssertionError(f"direction wrong: {found['direction']}")

    stitched = stitch_pair(upper, lower, found["dy"], found["dx"])
    expected = (tile_rows + true_dy, tile_cols - abs(true_dx))
    if stitched.shape != expected:
        raise AssertionError(f"stitched shape {stitched.shape}, expected {expected}")
    if stitched.min() <= 0:
        raise AssertionError("stitched canvas has empty pixels; the crop missed a gap")
    error = float(np.abs(stitched[:200, :].astype(float) - upper[:200, : expected[1]]).max())
    if error > 1e-3:
        raise AssertionError(f"blend altered the non-overlap region, max error {error}")
    return [
        f"  planted dy={true_dy} dx={true_dx}, recovered dy={found['dy']} dx={found['dx']}, "
        f"NCC {found['ncc']:.4f}",
        f"  reverse direction only {found['reverse_ncc']:.4f}; nulls {found['null_ncc']}",
        f"  stitched {stitched.shape[0]} x {stitched.shape[1]}, non-overlap unchanged "
        f"(max error {error:.2e})",
    ]


def test_edf_selection() -> list[str]:
    """Assert EDF resolves each region to its sharp plane and never to a dirty one.

    Two parts, and only the second covers the contamination defect.

    Part one plants two planes with different sharp halves and checks the focus
    measure picks the right plane per region. It passed while EDF still ran over
    every plane and it passes now, so on its own it could not have caught anything:
    a plane focused on the dish is genuinely sharp, and a test that only asks for
    sharpness is satisfied by it.

    Part two plants what the randomseed stack actually holds -- a plane that is both
    sharp and dish-bright, next to in-focus embryo planes -- and asserts two things.
    The plane set EDF receives excludes it, and no pixel of the output came from it.
    The planted debris plane sits entirely above every clean plane, so any output
    pixel above the clean ceiling can only have come from the debris, which makes
    the second assertion a statement about pixels rather than about internals.

    The part-two block first drives EDF over EVERY plane and requires the debris to
    win most of the frame. That is the guard that makes the following assertion
    mean something: if the planted stack did not reproduce the defect, the fix
    would pass this test for no reason.
    """
    from scipy.ndimage import gaussian_filter

    rng = np.random.default_rng(3)
    texture = rng.normal(0, 1, size=(128, 128)).astype(np.float32)
    left = np.zeros((128, 128), dtype=np.float32)
    right = np.zeros((128, 128), dtype=np.float32)
    left[:, :64] = texture[:, :64]
    right[:, 64:] = texture[:, 64:]
    plane_a = gaussian_filter(left, 0.4) + gaussian_filter(right, 6.0) + 100
    plane_b = gaussian_filter(left, 6.0) + gaussian_filter(right, 0.4) + 100

    chose_a = _local_variance(plane_a, 15) > _local_variance(plane_b, 15)
    left_ok = float(chose_a[:, 10:54].mean())
    right_ok = float((~chose_a)[:, 74:118].mean())
    if left_ok < 0.9 or right_ok < 0.9:
        raise AssertionError(f"focus measure failed: {left_ok:.1%} left, {right_ok:.1%} right")

    # A stack shaped like randomseed/embryo1/Pos0: plane 0 focused on the dish,
    # planes 1-5 on the embryo with focus peaking in the middle. The dish plane is
    # bright (1.8x the background, as measured on that stack) AND the sharpest plane
    # in the stack, because debris resolves better than tissue.
    grain = rng.normal(0, 1, size=(160, 160)).astype(np.float32)
    tissue = gaussian_filter(rng.normal(0, 1, size=(160, 160)).astype(np.float32), 1.2)
    dish = 10800.0 + 700.0 * gaussian_filter(grain, 0.5)
    embryo = [5900.0 + 900.0 * gaussian_filter(tissue, blur) for blur in (3.0, 1.2, 0.3, 1.2, 3.0)]
    stack = np.stack([dish, *embryo]).astype(np.uint16)

    clean_ceiling = int(stack[1:].max())
    if int(stack[0].min()) <= clean_ceiling:
        raise AssertionError(
            f"planted stack is not separable: dish plane dips to {stack[0].min()} while the clean "
            f"planes reach {clean_ceiling}, so 'came from the dish plane' is not decidable"
        )

    profile = {
        "n_planes": len(stack),
        "background": [corner_background(p) for p in stack],
        "focus": [focus_score(p) for p in stack],
    }
    profile["median_background"] = float(np.median(profile["background"]))
    flags = flag_contaminated(profile, 1.05)
    if flags["flagged"] != [0]:
        raise AssertionError(f"expected the dish plane flagged, got {flags['flagged']}")
    if int(np.argmax(profile["focus"])) != 0:
        raise AssertionError(
            "the planted dish plane is not the sharpest plane, so this stack does not reproduce "
            "the defect: EDF preferred plane 0 because it wins on focus, not despite losing"
        )

    plane_of = (lambda i: stack[i])
    every_plane = extended_depth_of_field(plane_of, list(range(len(stack))), 15, stack.dtype)
    from_dish = float(np.mean(every_plane > clean_ceiling))
    if from_dish < 0.9:
        raise AssertionError(
            f"over every plane the debris took only {from_dish:.1%} of the frame; this stack does "
            "not reproduce the defect, so the assertion below would pass vacuously"
        )

    chosen = choose_edf_planes(flags)
    if 0 in chosen:
        raise AssertionError(f"EDF plane set {chosen} still contains the contaminated plane")
    clean_edf = extended_depth_of_field(plane_of, chosen, 15, stack.dtype)
    leaked = float(np.mean(clean_edf > clean_ceiling))
    if leaked > 0.0:
        raise AssertionError(
            f"EDF over planes {chosen} still drew {leaked:.2%} of its pixels from the contaminated "
            f"plane (above the {clean_ceiling}-count clean ceiling)"
        )
    return [
        f"  left half sharp in plane A: selected A on {left_ok:.1%} of pixels",
        f"  right half sharp in plane B: selected B on {right_ok:.1%} of pixels",
        f"  planted dish plane: background {profile['background'][0]:.0f} vs "
        f"{profile['median_background']:.0f} median ({flags['ratios'][0]:.2f}x), and it is the "
        f"sharpest plane in the stack",
        f"  over all {len(stack)} planes the debris wins {from_dish:.1%} of the frame (the defect)",
        f"  EDF plane set {chosen} excludes it; {leaked:.0%} of the output sits above the "
        f"{clean_ceiling}-count clean ceiling",
    ]


def run_selftests() -> int:
    blocks = [
        ("GFP green LUT is monotonic in luminance", test_green_lut_monotonic),
        ("the shared-range check can fail", test_range_check_can_fail),
        ("contamination filter and focus window", test_plane_selection),
        ("depth is (N-1) x step", test_depth_arithmetic),
        ("stitch offset search recovers a planted shift", test_stitch_recovers_known_shift),
        ("EDF selects an in-focus, uncontaminated plane", test_edf_selection),
    ]
    for index, (title, test) in enumerate(blocks, start=1):
        print("=" * 78)
        print(f"SELF TEST {index}: {title}")
        print("=" * 78)
        for line in test():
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


def load_sidecar(path: Path) -> tuple[dict[str, Any], list[str]]:
    if not path.is_file():
        return {}, []
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload.get("fovs", {}), payload.get("batch_caveats", [])


def read_stage_position(metadata_path: Path) -> tuple[float, float] | None:
    """Pull the first XPositionUm / YPositionUm out of a Micro-Manager sidecar.

    Read-only, and only used to cross-check the offset the images already gave.
    `_io.parse_mm_metadata` does not expose stage coordinates and belongs to
    another agent, so this reads the file directly rather than changing it.
    """
    if not metadata_path.is_file():
        return None
    text = metadata_path.read_text(errors="ignore")[:400_000]
    xs = re.findall(r'"XPositionUm":\s*([-\d.]+)', text)
    ys = re.findall(r'"YPositionUm":\s*([-\d.]+)', text)
    if not xs or not ys:
        return None
    return float(xs[0]), float(ys[0])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--manifest", default=None, help="default: <base>/manifest.csv")
    parser.add_argument("--sidecar", default=None, help=f"default: <base>/{SIDECAR_NAME}")
    parser.add_argument("--qc-dir", default=None, help="default: <base>/qc")
    parser.add_argument("--bg-ratio-threshold", type=float, default=1.05,
                        help="drop a plane whose off-embryo background exceeds its stack median "
                             "by more than this ratio (default 1.05)")
    parser.add_argument("--percentiles", nargs=2, type=float, default=[0.5, 99.9],
                        metavar=("LOW", "HIGH"), help="pooled percentiles for the shared range")
    parser.add_argument("--auto-percentiles", nargs=2, type=float, default=[1.0, 99.5],
                        metavar=("LOW", "HIGH"), help="per-image percentiles for the auto range")
    parser.add_argument("--edf-window", type=int, default=15)
    parser.add_argument("--no-edf", action="store_true", help="skip the EDF projection")
    parser.add_argument("--no-stitch", action="store_true", help="skip the stitched composite")
    parser.add_argument("--stitch-offset", nargs=2, type=int, default=None, metavar=("DY", "DX"),
                        help="force the stitch offset instead of measuring it")
    parser.add_argument("--fine-rotate", action="store_true",
                        help="also apply fine_angle_deg; interpolates, so the output is no longer "
                             "the measured pixels")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:  # noqa: C901
    args = parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)
    if args.selftest:
        return run_selftests()

    base = Path(args.base)
    manifest_path = Path(args.manifest) if args.manifest else base / "manifest.csv"
    sidecar_path = Path(args.sidecar) if args.sidecar else base / SIDECAR_NAME
    qc_dir = Path(args.qc_dir) if args.qc_dir else base / "qc"
    panels_dir = qc_dir / "panels"

    if not manifest_path.is_file():
        logger.error("no manifest at %s; run 01_probe.py first", manifest_path)
        return 1
    rows = read_manifest(manifest_path)
    if not rows:
        logger.error("manifest %s has no rows", manifest_path)
        return 1

    sidecar, batch_caveats = load_sidecar(sidecar_path)
    if not sidecar:
        logger.warning("no orientation sidecar at %s; rendering as acquired", sidecar_path)

    # Resolve channels and profile every stack before any projection is taken:
    # the window count is the minimum across FOVs, so it is not knowable per FOV.
    prepared: list[dict[str, Any]] = []
    failures: list[tuple[str, str]] = []
    for row in rows:
        key = f"{row['arm']}/{row['embryo']}/{row['position']}"
        channel_names = [n for n in (row.get("channel_names") or "").split("|") if n]
        roles = classify_channels(channel_names)
        bf_index = int(row["bf_channel_index"]) if row.get("bf_channel_index") not in (None, "") else roles["bf_index"]
        gfp_index = int(row["gfp_channel_index"]) if row.get("gfp_channel_index") not in (None, "") else roles["gfp_index"]
        if bf_index is None or gfp_index is None:
            failures.append((key, "brightfield or GFP channel index unresolved"))
            continue
        logger.info("%s: profiling planes", key)
        try:
            profile = profile_planes(Path(row["path"]), gfp_index)
        except (OSError, ValueError) as exc:
            logger.error("%s: %s", key, exc)
            failures.append((key, str(exc)))
            continue
        flags = flag_contaminated(profile, args.bg_ratio_threshold)
        run = longest_contiguous_run(flags["clean"])
        prepared.append({
            "key": key, "row": row, "bf_index": bf_index, "gfp_index": gfp_index,
            "profile": profile, "flags": flags, "clean_run": run,
            "channel_names": channel_names,
        })

    if not prepared:
        logger.error("no FOV could be profiled")
        for key, message in failures:
            logger.error("  %s: %s", key, message)
        return 1

    window_count = min(len(item["clean_run"]) for item in prepared)
    windows: dict[str, dict[str, Any]] = {}
    for item in prepared:
        z_step = float(item["row"]["z_step_um"]) if item["row"].get("z_step_um") else 0.0
        window = choose_window(item["clean_run"], item["profile"]["focus"], window_count)
        # EDF gets the whole clean run, the MIP gets a matched count out of it.
        edf_planes = choose_edf_planes(item["flags"])
        item["window"] = window
        item["edf_planes"] = edf_planes
        windows[item["key"]] = {
            "n_planes": item["profile"]["n_planes"],
            "flagged": item["flags"]["flagged"],
            "ratios": item["flags"]["ratios"],
            "clean_run": [item["clean_run"][0], item["clean_run"][-1]],
            "window": window,
            "depth_um": depth_um(len(window), z_step),
            "edf_planes": edf_planes,
            "edf_depth_um": depth_um(len(edf_planes), z_step),
            "z_step_um": z_step,
            "sharpest": int(max(item["clean_run"], key=lambda i: item["profile"]["focus"][i])),
        }

    print()
    print("=" * 78)
    print("PLANE SELECTION, MEASURED PER FOV")
    print("=" * 78)
    print(f"  contamination threshold: background > {args.bg_ratio_threshold}x the stack median")
    print(f"  matched plane count: {window_count} (smallest clean run across FOVs)")
    print()
    for key in sorted(windows):
        info = windows[key]
        dropped = ", ".join(f"{i}({info['ratios'][i]:.2f}x)" for i in info["flagged"]) or "none"
        print(f"  {key}")
        print(f"    {info['n_planes']} planes, dropped {dropped}, clean run "
              f"{info['clean_run'][0]}-{info['clean_run'][1]}, sharpest {info['sharpest']}")
        print(f"    MIP window {info['window'][0]}-{info['window'][-1]} "
              f"({len(info['window'])} planes = {info['depth_um']:g} um)")
        print(f"    EDF planes {info['edf_planes'][0]}-{info['edf_planes'][-1]} "
              f"({len(info['edf_planes'])} planes = {info['edf_depth_um']:g} um), "
              "the whole clean run")

    # Project.
    want_edf = not args.no_edf
    projections = [p for p in PROJECTIONS if want_edf or not p.startswith("edf")]
    loaded: list[dict[str, Any]] = []
    for item in prepared:
        logger.info("%s: projecting MIP window %s, EDF planes %s",
                    item["key"], item["window"], item["edf_planes"] if want_edf else "none")
        try:
            brightfield = read_projections(
                Path(item["row"]["path"]), item["bf_index"], item["window"], False, args.edf_window
            )
            gfp = read_projections(
                Path(item["row"]["path"]), item["gfp_index"], item["window"], want_edf,
                args.edf_window, item["edf_planes"],
            )
        except (OSError, ValueError) as exc:
            logger.error("%s: %s", item["key"], exc)
            failures.append((item["key"], str(exc)))
            continue
        loaded.append({**item, "brightfield": brightfield, "gfp": gfp,
                       "exposures": parse_exposure(item["row"].get("exposure_ms_per_channel", "")),
                       "bf_channel_name": item["channel_names"][item["bf_index"]]
                       if item["bf_index"] < len(item["channel_names"]) else "",
                       "gfp_channel_name": item["channel_names"][item["gfp_index"]]
                       if item["gfp_index"] < len(item["channel_names"]) else ""})

    if not loaded:
        logger.error("no FOV could be projected")
        return 1

    low, high = args.percentiles
    ranges = {
        "brightfield": shared_display_range(
            [i["brightfield"]["mip_matched_focus"] for i in loaded], low, high
        ),
        "gfp": shared_display_range([i["gfp"]["mip_matched_focus"] for i in loaded], low, high),
    }

    # Did the plane selection actually remove the cross-arm offset? This is the
    # number the whole exercise is for, so it is measured and gated, not assumed.
    per_fov_background = {
        item["key"]: corner_background(item["gfp"]["mip_matched_focus"]) for item in loaded
    }
    span = ranges["gfp"]["vmax"] - ranges["gfp"]["vmin"]
    spread = max(per_fov_background.values()) - min(per_fov_background.values())
    background_check = {
        "per_fov": per_fov_background, "spread": spread,
        "fraction": spread / span if span > 0 else float("inf"),
        "threshold": args.bg_ratio_threshold,
    }

    print()
    print("=" * 78)
    print("CROSS-ARM BACKGROUND AFTER SELECTION")
    print("=" * 78)
    for key, value in sorted(per_fov_background.items()):
        print(f"  {key:<32} off-embryo GFP background {value:8.0f}")
    print(f"  spread {spread:.0f} counts = {background_check['fraction']:.1%} of the "
          f"{span:.0f}-count GFP display span (limit {MAX_BACKGROUND_OFFSET_FRACTION:.0%})")
    if background_check["fraction"] > MAX_BACKGROUND_OFFSET_FRACTION:
        print()
        print("  ERROR: the arms still differ in background by more than the limit. A cross-arm")
        print("  brightness comparison on these panels would be reading acquisition, not biology.")
        print("  Try a stricter --bg-ratio-threshold.")
        return 1

    # Stitch.
    stitch_info: dict[str, Any] | None = None
    stitched_bundle: dict[str, Any] | None = None
    if not args.no_stitch:
        groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for item in loaded:
            groups.setdefault((item["row"]["arm"], item["row"]["embryo"]), []).append(item)
        for (arm, embryo), members in sorted(groups.items()):
            if len(members) != 2:
                continue
            members.sort(key=lambda m: m["row"]["position"])
            first, second = members
            transforms = [
                (sidecar.get(m["key"], {}).get("rot90_k", 0),
                 sidecar.get(m["key"], {}).get("flip_lr", False),
                 sidecar.get(m["key"], {}).get("flip_ud", False)) for m in members
            ]
            if transforms[0] != transforms[1]:
                logger.warning("%s/%s: positions have different orientation transforms; not "
                               "stitching", arm, embryo)
                continue
            if args.stitch_offset:
                dy, dx = args.stitch_offset
                rows_ = first["brightfield"]["mip_all"].shape[0]
                found = {"dy": dy, "dx": dx, "ncc": float("nan"), "direction": "first_on_top",
                         "reverse_ncc": float("nan"), "null_ncc": [],
                         "overlap_rows": rows_ - dy, "stitched_rows": rows_ + dy}
                logger.warning("using the forced offset dy=%d dx=%d without measuring it", dy, dx)
            else:
                logger.info("%s/%s: measuring the tile offset", arm, embryo)
                found = find_stitch_offset(
                    first["brightfield"]["mip_all"], second["brightfield"]["mip_all"]
                )
            upper_item, lower_item = (
                (first, second) if found["direction"] == "first_on_top" else (second, first)
            )
            stages = [
                read_stage_position(Path(m["row"]["path"]).with_name(
                    Path(m["row"]["path"]).name.replace(".ome.tif", "_metadata.txt")))
                for m in members
            ]
            stage_dy = abs(stages[1][1] - stages[0][1]) if all(stages) else float("nan")
            tile_height, tile_width = first["brightfield"]["mip_all"].shape
            stitch_info = {
                **found, "arm": arm, "embryo": embryo,
                "upper": upper_item["row"]["position"], "lower": lower_item["row"]["position"],
                "stage_dy_um": stage_dy,
                "pixel_size_um": stage_dy / found["dy"] if found["dy"] else float("nan"),
                "tile_height_px": tile_height, "tile_width_px": tile_width,
                "stitched_cols": tile_width - abs(found["dx"]),
            }
            stitched_bundle = {"upper": upper_item, "lower": lower_item, "info": stitch_info}
            print()
            print("=" * 78)
            print(f"STITCH: {arm}/{embryo}, measured from the pixels")
            print("=" * 78)
            print(f"  {stitch_info['upper']} is the UPPER tile, {stitch_info['lower']} the lower")
            print(f"  dy={found['dy']} px, dx={found['dx']} px, NCC {found['ncc']:.4f}")
            print(f"  opposite direction only {found['reverse_ncc']:.4f}; wrong offsets "
                  f"{found['null_ncc']}")
            print(f"  overlap {found['overlap_rows']} rows, canvas {found['stitched_rows']} x "
                  f"{stitch_info['stitched_cols']} px")
            print(f"  stage dY {stage_dy:.1f} um / {found['dy']} px = "
                  f"{stitch_info['pixel_size_um']:.4f} um/px (metadata says 0.14, stale)")
            print("  DISPLAY ONLY: overlap double-counted, blended pixels interpolated")
            break

    # Build the panel plan. Limits are computed here, before anything is written:
    # percentiles are permutation invariant, so the auto range does not need the
    # oriented array, which is what lets the range check run first.
    pixel_size_um = stitch_info["pixel_size_um"] if stitch_info else float("nan")
    plan: list[dict[str, Any]] = []

    def add_to_plan(item: dict[str, Any], meta: dict[str, Any], arrays: dict, stitched: bool):
        entry = sidecar.get(meta["sidecar_key"], {})
        transform = {
            "rot90_k": int(entry.get("rot90_k", 0)),
            "flip_lr": bool(entry.get("flip_lr", False)),
            "flip_ud": bool(entry.get("flip_ud", False)),
        }
        for projection in projections:
            for channel in ("brightfield", "gfp"):
                if channel == "brightfield" and projection.startswith("edf"):
                    continue
                source = arrays.get((projection, channel))
                if source is None:
                    continue
                modes = ["shared"] if channel == "brightfield" else ["shared", "auto"]
                for mode in modes:
                    limits = (
                        ranges[channel] if mode == "shared"
                        else auto_display_range(source, *args.auto_percentiles)
                    )
                    name = (
                        f"{meta['arm']}_{meta['embryo']}_{meta['position']}"
                        f"{'_stitched' if stitched else ''}"
                        f"_{'BF' if channel == 'brightfield' else 'GFP'}"
                        f"_{projection}_{mode}.png"
                    )
                    plan.append({
                        "item": item, "meta": meta, "source": source, "transform": transform,
                        "entry": entry, "channel": channel, "projection": projection,
                        "contrast_mode": mode, "filename": name,
                        "norm": Normalize(vmin=limits["vmin"], vmax=limits["vmax"], clip=False),
                        "stitched": stitched,
                    })

    for item in loaded:
        row = item["row"]
        info = windows[item["key"]]
        arrays = {
            (projection, channel): item[channel][projection]
            for projection in projections for channel in ("brightfield", "gfp")
            if item[channel][projection] is not None
        }
        window_text = (
            f"MIP planes {info['window'][0]}–{info['window'][-1]} of {info['n_planes']} "
            f"({info['depth_um']:g} um), "
            + (f"dropped {info['flagged']} as out of focus" if info["flagged"]
               else "none dropped")
            # The header names both plane sets, because they differ on purpose and a
            # reader who sees only one will read the EDF panel against the wrong one.
            + (f"   ·   EDF planes {info['edf_planes'][0]}–{info['edf_planes'][-1]} "
               f"({info['edf_depth_um']:g} um), the whole clean run" if want_edf else "")
        )
        add_to_plan(item, {
            "sidecar_key": item["key"], "label": f"{row['arm']} / {row['embryo']} / {row['position']}",
            "arm": row["arm"], "embryo": row["embryo"], "position": row["position"],
            "role": ROLE_OF_ARM.get(row["arm"], UNKNOWN_ROLE), "exposures": item["exposures"],
            "brightfield_channel_name": item["bf_channel_name"],
            "gfp_channel_name": item["gfp_channel_name"],
            "window": info, "windows": [info], "window_text": window_text, "stitched": False,
        }, arrays, stitched=False)

    if stitched_bundle:
        upper, lower = stitched_bundle["upper"], stitched_bundle["lower"]
        info = stitched_bundle["info"]
        window = windows[upper["key"]]
        arrays = {}
        for projection in projections:
            for channel in ("brightfield", "gfp"):
                if upper[channel][projection] is None or lower[channel][projection] is None:
                    continue
                arrays[(projection, channel)] = stitch_pair(
                    upper[channel][projection], lower[channel][projection], info["dy"], info["dx"]
                )
        add_to_plan(upper, {
            "sidecar_key": upper["key"],
            "label": f"{info['arm']} / {info['embryo']} / {info['upper']}+{info['lower']}",
            "arm": info["arm"], "embryo": info["embryo"],
            "position": f"{info['upper']}+{info['lower']}",
            "role": ROLE_OF_ARM.get(info["arm"], UNKNOWN_ROLE), "exposures": upper["exposures"],
            "brightfield_channel_name": upper["bf_channel_name"],
            "gfp_channel_name": upper["gfp_channel_name"],
            "window": window,
            # Both tiles, in stitch order. Their MIP windows hold the same plane
            # count by construction; their EDF plane sets need not, so each panel
            # reports every set that went into it.
            "windows": [window, windows[lower["key"]]],
            "window_text": f"stitched; each tile MIP planes {window['window'][0]}–"
                           f"{window['window'][-1]} of {window['n_planes']}",
            "stitched": True,
        }, arrays, stitched=True)

    # Check the shared ranges BEFORE writing anything.
    print()
    print("=" * 78)
    print("SHARED DISPLAY RANGE, CHECKED BEFORE ANY PNG IS WRITTEN")
    print("=" * 78)
    try:
        range_check_lines = check_shared_ranges(plan, ranges)
    except AssertionError as exc:
        print(f"  FAILED: {exc}")
        print("  Nothing was written.")
        return 1
    for line in range_check_lines:
        print(line)
    print(f"  auto mode, per image: p{args.auto_percentiles[0]}/p{args.auto_percentiles[1]} "
          "-- presentation only")

    # Write.
    panel_rows: list[dict[str, Any]] = []
    composites: dict[str, Path] = {}
    extents: dict[str, dict[str, Any]] = {}
    grids: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}

    for spec in plan:
        meta = spec["meta"]
        window = meta["window"]
        oriented = apply_lossless(spec["source"], **spec["transform"])
        if args.fine_rotate and spec["entry"].get("fine_angle_deg"):
            oriented = ndi_rotate(
                oriented, spec["entry"]["fine_angle_deg"], reshape=True, order=1,
                mode="constant", cval=float(np.median(oriented)),
            )
        composite_key = f"{meta['label']}{' (stitched)' if spec['stitched'] else ''}"
        if spec["projection"] == "mip_all" and spec["channel"] == "brightfield":
            extents[composite_key] = measure_extent(oriented, pixel_size_um)

        width, height = save_panel(
            oriented, spec["norm"], cmap_for(spec["channel"]), panels_dir / spec["filename"]
        )
        report = plane_report(
            [panel_planes(spec["projection"], w) for w in meta["windows"]],
            window["z_step_um"],
            spec["stitched"],
        )
        planes, indices = report["n_planes"], report["indices"]
        exposure = meta["exposures"].get(meta[f"{spec['channel']}_channel_name"])
        exposure_text = f"{exposure:g} ms" if exposure else "exposure unknown"
        valid = (
            spec["contrast_mode"] == "shared"
            and spec["projection"] == "mip_matched_focus"
            and not spec["stitched"]
            and not args.fine_rotate
        )
        plane_text = report["text"]

        grids.setdefault(composite_key, {})[
            (spec["projection"], f"{spec['channel']}_{spec['contrast_mode']}")
        ] = {
            "image": oriented, "norm": spec["norm"], "projection": spec["projection"],
            "plane_text": plane_text, "exposure_text": exposure_text,
            "clipped_high": float(np.mean(oriented > spec["norm"].vmax)),
        }
        if want_edf and spec["channel"] == "brightfield" and spec["projection"] == "mip_all":
            grids[composite_key][("edf_clean", "brightfield_shared")] = grids[composite_key][
                (spec["projection"], f"{spec['channel']}_shared")
            ]

        panel_rows.append({
            "filename": f"panels/{spec['filename']}", "arm": meta["arm"], "role": meta["role"],
            "embryo": meta["embryo"], "position": meta["position"],
            "channel": "GFP" if spec["channel"] == "gfp" else "brightfield",
            "projection": spec["projection"], "contrast_mode": spec["contrast_mode"],
            "n_planes_projected": planes, "plane_indices": indices,
            "depth_um": report["depth"],
            "planes_dropped": ";".join(str(i) for i in window["flagged"]) or "none",
            "vmin": f"{spec['norm'].vmin:.1f}", "vmax": f"{spec['norm'].vmax:.1f}",
            "rot90_k": spec["transform"]["rot90_k"], "flip_lr": spec["transform"]["flip_lr"],
            "flip_ud": spec["transform"]["flip_ud"],
            "fine_angle_applied": bool(args.fine_rotate and spec["entry"].get("fine_angle_deg")),
            "exposure_ms": exposure if exposure else "",
            "width_px": width, "height_px": height, "stitched": spec["stitched"],
            "measurement_valid": valid,
            "caption_hint": (
                f"{meta['arm']} {meta['position']}"
                f"{' (stitched from 2 positions)' if spec['stitched'] else ''}, "
                f"{'GFP' if spec['channel'] == 'gfp' else 'brightfield'}, "
                f"{PROJECTION_LABEL[spec['projection']]}, {plane_text}, {exposure_text}, "
                f"{spec['contrast_mode']} contrast {spec['norm'].vmin:.0f}-{spec['norm'].vmax:.0f}. "
                "Head left, tail right, dorsal up."
                + ("" if valid else " Display only, not for measurement or arm comparison.")
            ),
        })

    for composite_key, grid in grids.items():
        spec = next(s for s in plan
                    if f"{s['meta']['label']}{' (stitched)' if s['stitched'] else ''}" == composite_key)
        meta = spec["meta"]
        composites[composite_key] = render_composite(
            {**spec["transform"], "fine_angle_deg": spec["entry"].get("fine_angle_deg", 0.0)},
            grid, meta,
            qc_dir / f"qc_{meta['arm']}_{meta['embryo']}_{meta['position']}"
            f"{'_stitched' if spec['stitched'] else ''}.png",
            projections,
        )

    # H2 regression guard: panels labelled with different plane counts must not
    # be byte-identical. Plane 0 used to dominate the maximum so completely that
    # the 16-plane and 11-plane GFP panels were the same pixels.
    identical_pairs = []
    by_key: dict[tuple[str, str, str], dict[str, np.ndarray]] = {}
    for spec in plan:
        composite_key = f"{spec['meta']['label']}{' (stitched)' if spec['stitched'] else ''}"
        by_key.setdefault((composite_key, spec["channel"], spec["contrast_mode"]), {})[
            spec["projection"]
        ] = spec["source"]
    for (composite_key, channel, mode), group in by_key.items():
        if "mip_all" in group and "mip_matched_focus" in group:
            if np.array_equal(group["mip_all"], group["mip_matched_focus"]):
                identical_pairs.append(f"{composite_key} {channel} {mode}")

    index_path = panels_dir / "panel_index.csv"
    write_panel_index(panel_rows, index_path)
    readme_path = write_readme(
        qc_dir / "README.md", ranges, list(args.auto_percentiles), windows, sidecar,
        batch_caveats, stitch_info, args.edf_window if want_edf else None, extents,
        background_check, range_check_lines,
    )

    written_names = {Path(r["filename"]).name for r in panel_rows}
    orphans = sorted(p.name for p in panels_dir.glob("*.png") if p.name not in written_names)

    print()
    print("=" * 78)
    print("OUTPUT")
    print("=" * 78)
    print(f"  panels          {len(panel_rows)} PNG(s) in {panels_dir}")
    valid = sum(1 for r in panel_rows if r["measurement_valid"])
    print(f"                  {valid} measurement_valid=True, {len(panel_rows) - valid} display-only")
    print(f"  panel index     {index_path}")
    for key, path in composites.items():
        print(f"  composite       {path}")
    print(f"  README          {readme_path}")

    print()
    print(f"  all-planes vs matched panels byte-identical: "
          f"{identical_pairs if identical_pairs else 'none (as it should be)'}")
    if identical_pairs:
        print("  WARNING: a projection label promises a difference the pixels do not have.")

    if orphans:
        print()
        print("=" * 78)
        print(f"STALE PANELS: {len(orphans)} PNG(s) in panels/ that this run did not write")
        print("=" * 78)
        for name in orphans:
            print(f"  {name}")
        print()
        print("  Left over from an earlier run. This script never deletes files.")
        print("  panel_index.csv is authoritative: a PNG that is not in it is stale.")

    if failures:
        print()
        print("=" * 78)
        print(f"ERROR: {len(failures)} FOV(s) could not be rendered")
        print("=" * 78)
        for key, message in failures:
            print(f"  {key}: {message}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
