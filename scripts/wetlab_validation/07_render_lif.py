#!/usr/bin/env python
"""Render Leica `.lif` series to standalone panels, one display range per acquisition class.

The Micro-Manager renderer is `05_qc_render.py`. This is its sibling for the
THUNDER `.lif` data and it reuses that module's green LUT, its corner-background
measurement, its panel writer and its read-the-range-back-off-the-Normalize
check, by loading it rather than copying it. Everything about z is gone: every
series in this file is a single optical plane, so there is no projection, no
focus window and no extended depth of field to choose.

What the module is for
----------------------
Two panels per series -- one transmitted-light locator, one fluorescence -- at
exactly the source pixel dimensions, with no annotation, and with a display
range that can only be shared between series the file says were acquired the
same way.

The one rule
------------
An *acquisition class* is a set of series whose class key is byte-identical.
The key is derived from the file by diffing every attribute of every `Image`
subtree across every series, then splitting the attributes that vary into the
key and an affirmative allowlist of attributes a human has certified cannot change
a pixel value. An attribute that varies and sits on neither list stops the run
and is named. That clause is what makes the next batch fail closed instead of
silently merging.

The class is simultaneously the set that shares a display range and the set
that may be compared. There is deliberately no tier where panels share a range
but may not be compared, because that tier is where a wrong figure comes from.

Verdicts, and the first token of every filename so `ls` clusters them:

    PAIR      class has >= 2 members, every gate passed, range pooled over the
              class. Comparable to its siblings and to nothing else.
    SOLO      class has exactly one member. Range from that member alone.
              Comparable to nothing.
    REFUSED   class has >= 2 members and a gate failed. No shared range exists.
              Each member renders on its own statistics. Comparable to nothing.

Brightfield never carries PAIR. It is a locator channel: shading correction is
off, its corner spread reaches over 3x, and it clips at the container ceiling in
five series, so no brightfield display range supports comparing anything.

What this batch permits
-----------------------
Every FP class in this file sits inside one construct, so no cross-construct
brightness comparison -- no ratio, no fold change, no ranking, no "brighter
than" -- is available from it in either channel at any magnification. FP
exposure takes two values that are perfectly confounded with construct. The
c03-versus-random figure the batch was shot for is not assemblable, and the
fix is a new imaging session, not a better renderer.

No photometric correction is applied for exposure, magnification or numerical
aperture. That is measured rather than assumed: `photometric_model_diagnostics`
fits each candidate model against the measured signal and every one of them
predicts worse than the mean. The file contains no calibration series, so no
correction factor is validatable even in principle.

Nothing is ever deleted. Overwriting this module's own output is the only
mutation it performs; a stale panel is named on stdout and left where it is.

Run the checks with `--selftest`. Several of them are mutation tests: they drive
a deliberately broken input through a gate and require it to raise, because a
check that cannot fail is worse than no check.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import inspect
import json
import logging
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # headless node, DISPLAY unset

import numpy as np
from matplotlib.colors import Normalize
from scipy.ndimage import label as ndi_label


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
# every sys.path entry, so every sibling loads by file location.
_ingest = _load_module(_HERE / "_ingest.py", "wetlab_validation_ingest")
_tracker = _load_module(_HERE / "_tracker.py", "wetlab_validation_tracker")
_qc = _load_module(_HERE / "05_qc_render.py", "wetlab_validation_qc_render")

# Reused rather than reimplemented. The LUT and the corner measurement have
# tests in `05_qc_render.py`; a second copy here would drift from them.
cmap_for = _qc.cmap_for
relative_luminance = _qc.relative_luminance
GFP_CMAP = _qc.GFP_CMAP
corner_background = _qc.corner_background
focus_score = _qc.focus_score
save_panel = _qc.save_panel
normalised_cross_correlation = _qc.normalised_cross_correlation

dataset_id = _ingest.dataset_id
find_dataset_id_collisions = _ingest.find_dataset_id_collisions
probe_lif = _ingest.probe_lif
classify_channels_generic = _ingest.classify_channels_generic
parse_series_name = _ingest.parse_series_name
lookup_alias = _tracker.lookup_alias
parse_tracker = _tracker.parse_tracker

logger = logging.getLogger("wetlab_validation.render_lif")

DEFAULT_BASE = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
DEFAULT_LIF = DEFAULT_BASE / "raw_lif/2026-08-10_thunder/20260810_agenticCRE_noto_V2.lif"
DEFAULT_OUT_ROOT = DEFAULT_BASE / "post-processed"
DEFAULT_CURATION = DEFAULT_BASE / "curation.csv"

REPORTER_FLUOROPHORE = "mNeonGreen"
ROLE_BF = "BF"
ROLE_FP = "FP"
ROLES = (ROLE_BF, ROLE_FP)

VERDICT_PAIR = "PAIR"
VERDICT_SOLO = "SOLO"
VERDICT_REFUSED = "REFUSED"

# `cmap_for` in `05_qc_render.py` keys on the Micro-Manager channel string, so
# the generic role maps to it at the call site. `FP` is the channel name
# everywhere the operator sees it; the fluorophore is a README field.
_CMAP_KEY = {ROLE_FP: "gfp", ROLE_BF: "brightfield"}


# --------------------------------------------------------------------------
# Gate thresholds
# --------------------------------------------------------------------------
#
# Every one of these is defensible, and G7 is the only one derived from a
# measured distribution on this batch -- its docstring carries the measurement.
# They are named here, printed beside their measured
# value in every README, and listed in the open questions the run prints, so a
# later reader can see which number a refusal rests on. Do not tune one to make
# a construct pass.

G1_SATURATION_LEVEL = 64535        # counts; "at the ceiling" for a 16-bit frame
G1_MAX_SATURATED_FRACTION = 1e-4
G2_MAX_BACKGROUND_RATIO = 1.5      # max/min corner background across members
G3_MAX_CORNER_RATIO = 1.10         # max/min of one member's four corner medians
G4_MIN_SPAN_COUNTS = 32            # 8 quantisation steps at the modal step of 4
G5_MAX_SINGLE_OBJECT_SHARE = 0.50  # of the pixels above vmax
G6_WARN_CLIPPED_LOW = 0.05
G6_MAX_CLIPPED_LOW = 0.50
G7_MAX_CLIPPED_HIGH = 0.0015       # of the pixels above vmax; measured, see gate_clip_ceiling
CORNER_FRACTION = 0.10
VMAX_PERCENTILE = 99.9
CONTAINER_CEILING = 65535
R12_MAX_VMAX = 60000               # a range reaching this is a full-container map


# --------------------------------------------------------------------------
# The class key, derived from the file
# --------------------------------------------------------------------------
#
# Paths are written with the channel block resolved to its role rather than to
# the Leica channel id, so `WideFieldChannelInfo(role=BF)@TL_Light-Intensity`
# addresses the transmitted-light block on any instrument that numbers its
# channels differently. That is what lets the coverage gate carry to the next
# batch instead of breaking on a new channel id.

_NODE_ID_ATTRS = ("Name", "Identifier", "DimID", "Channel", "ChannelTag", "Attribute")

# (a) The class key. An attribute here partitions the batch.
KEY_ATTRIBUTE_PATHS: tuple[str, ...] = (
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@Magnification",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@TotalVideoMag",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@NumericalAperture",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@ObjectiveName",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@ObjectiveNumber",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]@SameZoom",
    # The role's own camera settings.
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=SELF)@ExposureTime",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=SELF)@MicZoom",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=SELF)@FluoCubeName",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=SELF)@EmissionWavelength",
    # Every varying transmitted-light attribute, read from the transmitted-light
    # block. `TL_Light-Intensity` is written on BOTH channel blocks: on the
    # fluorescence block it reads a constant 160 across all 20 series, so
    # reading it there certifies "constant brightfield illumination", which is
    # false. It varies 140/160/210 on the block whose TL shutter is open.
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=BF)@TL_Light-Intensity",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=BF)@StereoTLBase_Aperture",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=BF)@StereoTLBase_Position",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role=BF)@StereoTLContrastMode",
    # Geometry.
    "/Image/ImageDescription[0]/Dimensions[0]/DimensionDescription(DimID=1)@Length",
    "/Image/ImageDescription[0]/Dimensions[0]/DimensionDescription(DimID=2)@Length",
)

# (b) The affirmative allowlist. Itemised, with the reason each attribute cannot
# change a pixel value, so a human can read the list and sign it. This is
# deliberately NOT a substring blocklist: a blocklist keyed on the token
# "position" swallows `StereoTLBase_Position`, which is a real transmitted-light
# setting that varies across this batch and belongs in the key.
ALLOWLIST_REASONS: dict[str, str] = {
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/AdditionalZPositionList[0]/AdditionalZPosition[0]@ZPosition":
        "stage focus height. Moves the specimen through focus; it does not change "
        "illumination, gain or exposure. Focus quality is measured from the pixels "
        "instead, and reported per panel.",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@ZPosition":
        "the same stage focus height on the camera block. Same reason.",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
    "/Autofocus-config[0]@OptimalStepSize":
        "autofocus search step. Describes how the software hunted for focus, not "
        "how the frame was exposed.",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@CompleteTime":
        "elapsed acquisition time for the series. A duration the software recorded "
        "after the fact; it is downstream of exposure, which is in the key.",
    "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]@AutoContrastGamma":
        "Leica display gamma. A viewer setting. This module maps with a linear "
        "Normalize and reads no Leica display field into any range.",
    "/Image/Attachment(Name=ViewerScaling)@Version":
        "version stamp on the viewer-scaling block. Metadata about a display "
        "record, and the display record itself is ignored.",
}
# The display fields, listed per role rather than per channel id. Leica writes a
# distinct pair on every series; honouring any of them would make the panels
# incomparable and would hide the exposure confound, because the variation runs
# opposite to the exposure difference.
for _role in ROLES:
    ALLOWLIST_REASONS[
        "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
        f"/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role={_role})@WhiteValue"
    ] = f"Leica display white point for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
        f"/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role={_role})@BlackValue"
    ] = f"Leica display black point for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        "/Image/Attachment(Name=HardwareSetting)/ATLCameraSettingDefinition[0]"
        f"/WideFieldChannelConfigurator[0]/WideFieldChannelInfo(role={_role})@BackgroundLUT"
    ] = f"Leica background LUT name for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        f"/Image/Attachment(Name=ViewerScaling)/ChannelScalingInfo(role={_role})@WhiteValue"
    ] = f"viewer scaling white point for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        f"/Image/Attachment(Name=ViewerScaling)/ChannelScalingInfo(role={_role})@BlackValue"
    ] = f"viewer scaling black point for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        f"/Image/Attachment(Name=ViewerScaling)/ChannelScalingInfo(role={_role})@GammaValue"
    ] = f"viewer scaling gamma for the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        f"/Image/Attachment(Name=ViewerScaling)/ChannelScalingInfo(role={_role})@Automatic"
    ] = f"whether the viewer autoscaled the {_role} channel. A viewer setting, not used."
    ALLOWLIST_REASONS[
        f"/Image/Attachment(Name=ViewerScaling)/ChannelScalingInfo(role={_role})@BackgroundLutName"
    ] = f"viewer background LUT for the {_role} channel. A viewer setting, not used."
del _role

# Nobody has signed the allowlist yet. `--allowlist-signed-by` records a name and
# the field lands in every README. Until it carries one, the panels are
# provisional and `human_reviewed` stays false. The coverage gate below is what
# actually blocks; the signature is what makes the exclusions somebody's
# judgement rather than this module's guess.
ALLOWLIST_SIGNED_BY: str | None = None

# The Leica display fields this module reads and does not use. Recorded per
# dataset as provenance, so the reason they are ignored is on the page.
IGNORED_DISPLAY_FIELDS = (
    "WhiteValue", "BlackValue", "ChannelScalingInfo", "AutoContrastGamma",
    "Gamma", "GammaValue", "LUT", "BackgroundLUT", "BackgroundLutName",
)


def _node_key(element: Any, sibling_index: int) -> str:
    """Address one XML node by an identifying attribute, else by sibling position.

    Positional addressing alone is not stable across this file: the
    `Attachment` blocks are written in a different order in different series, so
    `Attachment[4]` is `HardwareSetting` in one series and something else in the
    next. Keying on `Name` where a node has one turns 1 partially-present
    attribute into 366 comparable paths instead of several hundred phantom ones.
    """
    for attribute in _NODE_ID_ATTRS:
        value = element.attrib.get(attribute)
        if value is not None and str(value).strip():
            return f"{element.tag}({attribute}={value})"
    return f"{element.tag}[{sibling_index}]"


def flatten_image_attributes(
    image_element: Any, channel_roles: dict[str, int | None] | None = None
) -> dict[str, str]:
    """Flatten every attribute of one `Image` subtree to `path@name -> value`.

    `channel_roles` maps `BF`/`FP` to a channel index. When it is given, the
    channel blocks are addressed by role rather than by the Leica channel id, so
    the same path names a channel on a file that numbers its channels
    differently.
    """
    flat: dict[str, str] = {}
    for name, value in image_element.attrib.items():
        flat[f"/Image@{name}"] = value

    role_of_channel_id: dict[str, str] = {}
    role_of_position: dict[int, str] = {}
    if channel_roles:
        # `WideFieldChannelInfo` numbers channels from 2000. The de-duplicated
        # blocks are in channel order, so position maps to the role index.
        seen: list[str] = []
        for node in image_element.iter("WideFieldChannelInfo"):
            channel_id = str(node.attrib.get("Channel", ""))
            if channel_id and channel_id not in seen:
                seen.append(channel_id)
        for role, index in channel_roles.items():
            if index is None:
                continue
            role_of_position[int(index)] = role
            if 0 <= int(index) < len(seen):
                role_of_channel_id[seen[int(index)]] = role

    def walk(element: Any, path: str) -> None:
        counters: dict[str, int] = defaultdict(int)
        for child in element:
            index = counters[child.tag]
            counters[child.tag] += 1
            key = _node_key(child, index)
            if child.tag == "WideFieldChannelInfo":
                channel_id = str(child.attrib.get("Channel", ""))
                role = role_of_channel_id.get(channel_id)
                if role is not None:
                    key = f"WideFieldChannelInfo(role={role})"
            elif child.tag == "ChannelScalingInfo":
                role = role_of_position.get(index)
                if role is not None:
                    key = f"ChannelScalingInfo(role={role})"
            child_path = f"{path}/{key}"
            for name, value in child.attrib.items():
                flat.setdefault(f"{child_path}@{name}", value)
            walk(child, child_path)

    walk(image_element, "/Image")
    return flat


def diff_attributes(per_series: list[dict[str, str]]) -> dict[str, Any]:
    """Partition every attribute path into varying, constant and partly present.

    An attribute present in some series and absent in others is reported
    separately and treated as varying for coverage: an attribute that appears
    only sometimes is a difference between series, whatever its value.
    """
    union: set[str] = set()
    for flat in per_series:
        union |= set(flat.keys())

    varying: dict[str, list[str]] = {}
    constant: dict[str, str] = {}
    partial: dict[str, dict[str, Any]] = {}
    for path in sorted(union):
        values = [flat.get(path) for flat in per_series]
        present = [v for v in values if v is not None]
        distinct = sorted(set(present))
        if len(present) != len(values):
            partial[path] = {"n_present": len(present), "n_series": len(values),
                             "distinct": distinct}
        elif len(distinct) > 1:
            varying[path] = distinct
        else:
            constant[path] = distinct[0] if distinct else ""
    return {"varying": varying, "constant": constant, "partial": partial,
            "n_paths": len(union), "n_series": len(per_series)}


def _key_paths_for_role(role: str) -> tuple[str, ...]:
    """Resolve `role=SELF` in the key paths to a concrete role."""
    return tuple(p.replace("(role=SELF)", f"(role={role})") for p in KEY_ATTRIBUTE_PATHS)


def covered_paths() -> set[str]:
    """Every attribute path the key or the allowlist accounts for, over all roles."""
    covered = set(ALLOWLIST_REASONS)
    for role in ROLES:
        covered |= set(_key_paths_for_role(role))
    return covered


def check_attribute_coverage(diff: dict[str, Any]) -> list[str]:
    """Refuse the run when an attribute varies and sits on neither list. (R24)

    Raises `AssertionError` naming every uncovered attribute. This is the clause
    that makes the next batch fail closed: a new setting the operator changed
    stops the run rather than quietly merging two acquisition classes.
    """
    covered = covered_paths()
    differing = set(diff["varying"]) | set(diff["partial"])
    uncovered = sorted(differing - covered)
    if uncovered:
        detail = []
        for path in uncovered:
            if path in diff["varying"]:
                values = diff["varying"][path]
                shown = values if len(values) <= 4 else values[:4] + [f"...{len(values)} distinct"]
                detail.append(f"  {path}\n      varies: {shown}")
            else:
                info = diff["partial"][path]
                detail.append(
                    f"  {path}\n      present in {info['n_present']}/{info['n_series']} series"
                )
        raise AssertionError(
            f"{len(uncovered)} attribute(s) vary across the series and sit on neither the "
            "class key nor the reviewed allowlist. The run refuses rather than guess "
            "whether they can change a pixel value. Add each to KEY_ATTRIBUTE_PATHS or to "
            "ALLOWLIST_REASONS with a reason, then have a human sign it:\n" + "\n".join(detail)
        )
    return [
        f"  {diff['n_paths']} attribute path(s) over {diff['n_series']} series",
        f"  {len(diff['varying'])} vary, {len(diff['constant'])} constant, "
        f"{len(diff['partial'])} partly present",
        f"  every varying attribute is covered: "
        f"{len(set(diff['varying']) & covered_paths())} on the key or the allowlist",
        f"  allowlist signed by: {ALLOWLIST_SIGNED_BY or 'NOBODY YET -- panels are provisional'}",
    ]


def derive_class_key(flat: dict[str, str], role: str, source_basename: str) -> dict[str, Any]:
    """Build the acquisition-class key for one (series, channel role).

    Values are taken verbatim from the XML, so the digest is recomputable by
    hand from the printed key. No tolerance is applied anywhere: magnification
    2.411 and 2.473 are different classes. That is measured rather than
    fastidious -- those two c03 classes differ by 2.6% in magnification and
    around 2x in measured signal -- and any tolerance at or above 0.1% also
    merges a cross-construct pair whose um/px sit 0.081% apart.
    """
    key: dict[str, Any] = {
        "schema": "lif_acquisition_class_v1",
        "source_lif": source_basename,
        "channel_role": role,
    }
    for path in _key_paths_for_role(role):
        key[path] = flat.get(path)
    return key


def class_digest(key: dict[str, Any]) -> str:
    """8 hex of `blake2b` over the key as sorted JSON. Byte-identical or not equal.

    Floats are not reformatted here because the values are the file's own
    strings. A numeric field that arrives as a float anywhere is rendered with
    `f"{v:.9g}"` first, so the digest never depends on repr.
    """
    canonical = {}
    for name, value in key.items():
        canonical[name] = f"{value:.9g}" if isinstance(value, float) else value
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=4).hexdigest()


# --------------------------------------------------------------------------
# Measurement
# --------------------------------------------------------------------------


def corner_medians(plane: np.ndarray, fraction: float = CORNER_FRACTION) -> list[float]:
    """The four corner patch medians of one plane, in reading order."""
    height = max(1, int(plane.shape[0] * fraction))
    width = max(1, int(plane.shape[1] * fraction))
    patches = [
        plane[:height, :width], plane[:height, -width:],
        plane[-height:, :width], plane[-height:, -width:],
    ]
    return [float(np.median(patch)) for patch in patches]


def measure_plane(plane: np.ndarray, role: str) -> dict[str, Any]:
    """Every statistic a gate, a README or a caption needs, from one plane.

    `focus_score_normalised` divides the raw focus score by the squared
    background-subtracted contrast. The raw score scales as contrast squared, so
    the 5.748x exposure step between the two halves of this batch inflates it by
    around 33x and the raw ranking is an exposure ranking. Only the normalised
    score is ever written to a comparative field, and only inside one class.
    """
    values = plane.astype(np.float64, copy=False)
    corners = corner_medians(plane)
    background = corner_background(plane, CORNER_FRACTION)
    percentiles = np.percentile(values, [50.0, 99.0, VMAX_PERCENTILE, 99.99])
    p50, p99, p999, p9999 = (float(v) for v in percentiles)
    maximum = float(values.max())
    near_ceiling = int(np.count_nonzero(plane >= 65000))
    at_ceiling = int(np.count_nonzero(plane >= CONTAINER_CEILING))
    saturated = int(np.count_nonzero(plane >= G1_SATURATION_LEVEL))
    corner_ratio = max(corners) / min(corners) if min(corners) > 0 else float("inf")
    signal = p999 - background
    raw_focus = focus_score(plane)
    contrast = p99 - background
    normalised_focus = float(raw_focus / (contrast * contrast)) if contrast > 0 else None
    return {
        "channel_role": role,
        "height": int(plane.shape[0]),
        "width": int(plane.shape[1]),
        "dtype": str(plane.dtype),
        "corner_medians": corners,
        "corner_ratio": float(corner_ratio),
        "flat_field_suspect": bool(corner_ratio > G3_MAX_CORNER_RATIO),
        "corner_background": float(background),
        "p50": p50, "p99": p99, "p99_9": p999, "p99_99": p9999,
        "max": maximum,
        "min": float(values.min()),
        "pixels_at_or_above_65000": near_ceiling,
        "pixels_at_container_ceiling": at_ceiling,
        "pixels_at_or_above_saturation_level": saturated,
        "saturated_fraction": float(saturated / values.size),
        "signal_above_background": float(signal),
        "focus_score_raw": float(raw_focus),
        "focus_score_normalised": normalised_focus,
    }


def largest_component_share(plane: np.ndarray, vmax: float) -> dict[str, Any]:
    """How much of the above-vmax area sits in one connected object. (G5)

    A single bright speck of debris can set a class ceiling on its own, and the
    panel then renders the specimen dark for a reason nothing in the metadata
    records. This does not guess whether an object is debris; it reports whether
    the ceiling rests on one object, and the gate refuses when it does.
    """
    mask = plane > vmax
    total = int(mask.sum())
    if total == 0:
        return {"n_above": 0, "n_components": 0, "largest_share": 0.0,
                "largest_pixels": 0, "set_by_one_object": False}
    labelled, n_components = ndi_label(mask)
    counts = np.bincount(labelled.ravel())[1:]
    largest = int(counts.max()) if counts.size else 0
    share = float(largest / total)
    return {
        "n_above": total, "n_components": int(n_components),
        "largest_pixels": largest, "largest_share": share,
        "set_by_one_object": bool(share > G5_MAX_SINGLE_OBJECT_SHARE),
    }


SAME_FIELD_SUSPECT_NCC = 0.5


def field_overlap(planes: list[np.ndarray], names: list[str],
                  step: int = 4) -> dict[str, Any]:
    """Pairwise field similarity across a class, to catch one specimen counted twice.

    Two members of a class are meant to be two specimens. When their frames
    correlate strongly they are the same field, and putting them side by side
    presents one specimen as two -- a duplicate wearing the label of a replicate,
    which no display-range rule can catch and no reader can see.

    This is measured on this batch rather than hypothetical. Two series in one c03
    class correlate at about 0.88 in transmitted light while the other c03 class
    correlates at about 0.07, so the same file contains both a repeated field and
    a genuine pair of specimens, under metadata that cannot tell them apart.

    The threshold is not derived from anything, so this reports and flags and does
    not gate. A human decides whether a flagged pair is one specimen.
    """
    pairs = []
    for i, left in enumerate(planes):
        for j in range(i + 1, len(planes)):
            value = normalised_cross_correlation(left[::step, ::step],
                                                 planes[j][::step, ::step])
            pairs.append({"left": names[i], "right": names[j],
                          "ncc": round(float(value), 4),
                          "same_field_suspect": bool(value > SAME_FIELD_SUSPECT_NCC)})
    return {
        "pairs": pairs,
        "threshold": SAME_FIELD_SUSPECT_NCC,
        "any_same_field_suspect": any(p["same_field_suspect"] for p in pairs),
        "note": ("a high correlation means the members are the same field, so they are one "
                 "specimen rather than two. The threshold is untuned and this flags rather "
                 "than gating."),
    }


def clipped_fractions(plane: np.ndarray, vmin: float, vmax: float) -> dict[str, float]:
    """The fraction of a plane the display range sends to pure black and to white."""
    size = plane.size
    return {
        "clipped_low_fraction": float(np.count_nonzero(plane < vmin) / size),
        "clipped_high_fraction": float(np.count_nonzero(plane > vmax) / size),
    }


# --------------------------------------------------------------------------
# Gates
# --------------------------------------------------------------------------
#
# A gate withholds output. None of them prints a warning beside a panel it
# disagreed with: the refusal is the verdict token at the front of the filename,
# a row in COMPARABILITY.csv, and in the case of a degenerate range, no file.


def gate_saturation(stats: list[dict[str, Any]], role: str) -> dict[str, Any] | None:
    """G1. Refuse a fluorescence class holding a member at the container ceiling.

    Brightfield is exempt: it clips at exactly 65535 in five series of this file
    and it never carries a shared range anyway.
    """
    if role != ROLE_FP:
        return None
    for member in stats:
        fraction = member["saturated_fraction"]
        if fraction > G1_MAX_SATURATED_FRACTION:
            return {
                "gate": "G1_saturation", "member": member["dataset_id"],
                "measured": fraction, "threshold": G1_MAX_SATURATED_FRACTION,
                "reason": (
                    f"{member['dataset_id']} has {fraction:.3e} of pixels at or above "
                    f"{G1_SATURATION_LEVEL} counts, over the {G1_MAX_SATURATED_FRACTION:.0e} "
                    "limit. Above the ceiling the true value is unknown, so a shared range "
                    "cannot be built over it."
                ),
            }
    return None


def gate_background_agreement(stats: list[dict[str, Any]], role: str) -> dict[str, Any] | None:
    """G2. Refuse a class whose members disagree on their off-specimen level.

    This is the gate that catches mismatched exposure and a plane focused on the
    dish. Brightfield is exempt.
    """
    if role != ROLE_FP or len(stats) < 2:
        return None
    levels = [m["corner_background"] for m in stats]
    low, high = min(levels), max(levels)
    ratio = high / low if low > 0 else float("inf")
    if ratio > G2_MAX_BACKGROUND_RATIO:
        return {
            "gate": "G2_background_agreement", "member": None,
            "measured": ratio, "threshold": G2_MAX_BACKGROUND_RATIO,
            "reason": (
                f"corner background runs {low:.1f} to {high:.1f} counts across the class, a "
                f"ratio of {ratio:.4f} over the {G2_MAX_BACKGROUND_RATIO} limit. The members "
                "were not exposed alike, or one is focused on the dish."
            ),
        }
    return None


def gate_flat_field(stats: list[dict[str, Any]], role: str) -> dict[str, Any] | None:
    """G3. Refuse a class holding a member whose own frame vignettes.

    Shading correction is off on every series in this file, so every frame
    vignettes somewhat. A member whose four corners disagree by more than the
    threshold carries a gradient large enough that where in the frame the
    specimen sat changes its apparent brightness. Brightfield is exempt.
    """
    if role != ROLE_FP or len(stats) < 2:
        return None
    for member in stats:
        if member["corner_ratio"] > G3_MAX_CORNER_RATIO:
            return {
                "gate": "G3_flat_field", "member": member["dataset_id"],
                "measured": member["corner_ratio"], "threshold": G3_MAX_CORNER_RATIO,
                "reason": (
                    f"{member['dataset_id']} has four corner medians "
                    f"{[round(c, 1) for c in member['corner_medians']]}, a max/min of "
                    f"{member['corner_ratio']:.4f} over the {G3_MAX_CORNER_RATIO} limit. "
                    "Shading correction was off, so position in the frame changes apparent "
                    "brightness by more than the class can absorb."
                ),
            }
    return None


def gate_dynamic_range(vmin: float, vmax: float) -> dict[str, Any] | None:
    """G4. Refuse a degenerate range instead of widening it.

    `auto_display_range` in the Micro-Manager renderer widens a degenerate range
    with `vmin + 1.0`. That turns an unusable range into a usable-looking one, so
    nothing downstream can tell the difference. This refuses instead.
    """
    span = vmax - vmin
    if vmax <= vmin:
        return {"gate": "G4_dynamic_range", "member": None, "measured": span, "threshold": 0,
                "reason": f"vmax {vmax:.1f} is not above vmin {vmin:.1f}; the range is empty "
                          "or inverted."}
    if span < G4_MIN_SPAN_COUNTS:
        return {"gate": "G4_dynamic_range", "member": None, "measured": span,
                "threshold": G4_MIN_SPAN_COUNTS,
                "reason": (
                    f"the range spans {span:.1f} counts, under the {G4_MIN_SPAN_COUNTS}-count "
                    "minimum. That is a handful of quantisation steps, so the panel would show "
                    "read noise stretched to full contrast."
                )}
    return None


def gate_anti_speck(planes: list[np.ndarray], stats: list[dict[str, Any]],
                    vmax: float) -> dict[str, Any] | None:
    """G5. Refuse a range whose ceiling rests on one bright object."""
    for plane, member in zip(planes, stats):
        speck = largest_component_share(plane, vmax)
        if speck["set_by_one_object"]:
            return {
                "gate": "G5_anti_speck", "member": member["dataset_id"],
                "measured": speck["largest_share"], "threshold": G5_MAX_SINGLE_OBJECT_SHARE,
                "reason": (
                    f"{member['dataset_id']} puts {speck['largest_share']:.1%} of its "
                    f"{speck['n_above']} above-ceiling pixels in one connected object of "
                    f"{speck['largest_pixels']} pixels. The ceiling is set by that object, "
                    "not by the specimen."
                ),
            }
    return None


def gate_clip_floor(planes: list[np.ndarray], stats: list[dict[str, Any]],
                    vmin: float, vmax: float) -> dict[str, Any] | None:
    """G6. Refuse a range that sends over half of a member to pure black."""
    for plane, member in zip(planes, stats):
        clipped = clipped_fractions(plane, vmin, vmax)["clipped_low_fraction"]
        if clipped > G6_MAX_CLIPPED_LOW:
            return {
                "gate": "G6_clip_floor", "member": member["dataset_id"],
                "measured": clipped, "threshold": G6_MAX_CLIPPED_LOW,
                "reason": (
                    f"{member['dataset_id']} sends {clipped:.1%} of its pixels below vmin "
                    f"{vmin:.1f}, over the {G6_MAX_CLIPPED_LOW:.0%} limit. The range is upside "
                    "down for this member."
                ),
            }
    return None


def gate_clip_ceiling(planes: list[np.ndarray], stats: list[dict[str, Any]],
                      vmin: float, vmax: float) -> dict[str, Any] | None:
    """G7. Refuse a range that sends more of a member to white than the ceiling rule allows.

    The mirror of G6, and the guard the vmax rule did not have. `_pooled_vmax`
    takes the maximum of the per-member p99.9, so the class ceiling sits at or
    above every member's own p99.9 and at most the percentile complement -- 0.1%
    of a frame -- can lie above it. A member clipping more than that is
    arithmetic proof that the ceiling did not come from the maximum, which is
    what a dim member clipping a bright one looks like. That rule had a stated
    purpose and no check: inverting `max` to `min` inside `_pooled_vmax` left all
    24 self-tests green and published the pair, and the only trace was this
    fraction rising on one member with nothing to read it.

    The threshold is measured rather than picked round. Across the 40 panels this
    batch emits, `clipped_high_fraction` runs 0.000586 to 0.0010002, and across
    the four two-member fluorescence classes at their honest ceilings it reaches
    0.001000. That ceiling is the percentile complement plus one pixel of
    interpolation slack, not anything about the specimens: at 2048x2048 one pixel
    is 2.4e-7 of a frame. Putting the ceiling at the minimum instead took
    tbxta_image006 to 0.001878. 0.0015 sits between the two -- honest output has
    1.50x headroom under it and that inversion overshoots it by 1.25x -- and a
    limit of exactly 0.001 would fire on the honest batch, which is what the
    tolerance is for.

    What this gate does NOT do: catch every inversion. How far the fraction moves
    depends on how far apart the members' p99.9 sit. Measured on the same four
    classes, the same inversion gives 0.017993, 0.001878, 0.001160 and 0.001006,
    so it clears 0.0015 on two of them and not on the other two, whose members
    nearly tie. Lowering the limit to catch a near-tie would put it within a few
    percent of the arithmetic bound honest output already reaches. This gate
    bounds a property of the ceiling at run time;
    `test_pooled_vmax_is_max_of_per_member` is what holds the rule itself, and it
    does not depend on how far apart two members happen to be. Neither one alone
    is the guard.

    Not applied in `build_self_range`. A class of one takes its ceiling from its
    own p99.9, so the fraction above it is the percentile complement by
    definition and this gate could not fire there -- it would be a check that
    cannot fail. G6 is in that path because vmin comes from the corners rather
    than from a percentile, so it can genuinely be upside down for one member.
    """
    for plane, member in zip(planes, stats):
        clipped = clipped_fractions(plane, vmin, vmax)["clipped_high_fraction"]
        if clipped > G7_MAX_CLIPPED_HIGH:
            return {
                "gate": "G7_clip_ceiling", "member": member["dataset_id"],
                "measured": clipped, "threshold": G7_MAX_CLIPPED_HIGH,
                "reason": (
                    f"{member['dataset_id']} sends {clipped:.4%} of its pixels above vmax "
                    f"{vmax:.1f}, over the {G7_MAX_CLIPPED_HIGH:.2%} limit. The ceiling sits "
                    f"below this member's own p{VMAX_PERCENTILE}, so it did not come from the "
                    "maximum over the members and a dimmer member is clipping this one."
                ),
            }
    return None


def gate_container_range(vmin: float, vmax: float, role: str) -> dict[str, Any] | None:
    """R12. Refuse a range taken from the whole 16-bit container.

    Occupancy on this file is around 13% of the container, so a 0-65535 map
    renders every panel near-black. A range reaching the container ceiling is
    evidence that the range came from the container rather than from the data.
    """
    if role != ROLE_FP:
        return None
    if vmax >= R12_MAX_VMAX or vmin <= 0:
        return {"gate": "R12_container_range", "member": None, "measured": vmax,
                "threshold": R12_MAX_VMAX,
                "reason": (
                    f"the range {vmin:.1f}-{vmax:.1f} reaches the 16-bit container rather than "
                    "the data. Occupancy on this file is a small fraction of the container, so "
                    "a full-container map renders every panel near-black."
                )}
    return None


# --------------------------------------------------------------------------
# Display ranges
# --------------------------------------------------------------------------


def auto_display_range(record: dict[str, Any], *_args: Any, **_kwargs: Any) -> dict[str, Any]:
    """Refuse per-image autoscaling on the `.lif` path. (R4)

    Not a flag and not a documented-as-unsafe option: a call raises. Per-image
    autoscale maps each series' own high percentile to white, so a member with a
    weak signal and a member several times brighter both render with their
    brightest structure at pure white. Two panels made that way look like a
    comparison and are not one.
    """
    kind = record.get("source_kind") if isinstance(record, dict) else None
    raise NotImplementedError(
        "per-image autoscaling is not available for Leica .lif panels "
        f"(source_kind={kind!r}). Each series would map its own high percentile to white, "
        "so a dim series and a bright one would render identically. Use the acquisition "
        "class range: a class of one renders SOLO on its own limits, which is the same "
        "arithmetic carrying an honest label."
    )


def _pooled_vmin(stats: list[dict[str, Any]]) -> tuple[float, str]:
    """vmin is the MINIMUM corner background over the class members.

    Corners rather than a whole-frame low percentile, because a plane focused on
    the dish is bright everywhere and a frame percentile partly tracks the
    specimen.

    Minimum rather than median, because the camera pedestal is a large fraction
    of the reading at the low end of this batch: a median puts vmin above half
    of every member's own background, which renders that background pure black
    and absorbs an acquisition difference into the LUT. Taking the minimum leaves
    each member's own background as visible non-black grey, so a pedestal or
    exposure difference stays on the page where somebody can see it.
    """
    levels = [(m["corner_background"], m["dataset_id"]) for m in stats]
    value, source = min(levels, key=lambda pair: pair[0])
    return float(value), source


def _pooled_vmax(stats: list[dict[str, Any]]) -> tuple[float, str]:
    """vmax is the MAXIMUM of each member's own high percentile, on raw counts.

    Max-of-per-member rather than a percentile of the pooled pixels. Pooling
    weights the ceiling by how much empty field each member happens to contain,
    so a member framed loosely pulls the ceiling down and lets a dim member clip
    a bright one. Max-of-per-member is also independent of member count, which
    matters because one construct contributes 8 of the 20 series in this file.

    G7 is the guard on this rule and `test_pooled_vmax_is_max_of_per_member` pins
    it. Both exist because inverting this `max` to `min` -- the one mutation that
    does exactly the harm the paragraph above forbids -- used to leave every
    self-test green.
    """
    tops = [(m["p99_9"], m["dataset_id"]) for m in stats]
    value, source = max(tops, key=lambda pair: pair[0])
    return float(value), source


def build_class_range(
    members: list[dict[str, Any]], planes: list[np.ndarray], role: str
) -> dict[str, Any] | None:
    """One display range for one acquisition class, or None for a singleton.

    `members` carry `class_hash`, `class_key`, `dataset_id` and `stats`. The keys
    are recomputed here and compared: handing this function records from two
    classes raises rather than returning a range that spans them. There is no
    code path from two classes to one vmin/vmax, which makes R1 structural rather
    than documented.

    Returns None when the class has one member. A range pooled over one member
    would carry a shared label, pass any equality test and mean nothing, so the
    caller renders that member SOLO on its own limits instead.
    """
    if not members:
        raise AssertionError("build_class_range got an empty class")

    digests = {m["class_hash"] for m in members}
    if len(digests) != 1:
        raise AssertionError(
            f"build_class_range got {len(digests)} different acquisition classes "
            f"{sorted(digests)} for role {role}. A range spanning two classes would make "
            "every panel wearing it incomparable. The partition is wrong, not the range."
        )
    recomputed = {class_digest(m["class_key"]) for m in members}
    if recomputed != digests:
        raise AssertionError(
            f"class digests do not survive recomputation: carried {sorted(digests)}, "
            f"recomputed {sorted(recomputed)}. The key or the digest is broken."
        )
    roles = {m["class_key"]["channel_role"] for m in members}
    if roles != {role}:
        raise AssertionError(f"class holds roles {sorted(roles)} but was built for {role}")

    stats = [m["stats"] for m in members]
    for member, member_stats in zip(members, stats):
        member_stats.setdefault("dataset_id", member["dataset_id"])

    if len(members) == 1:
        return None

    overlap = field_overlap(planes, [m["dataset_id"] for m in members])

    # Gates that decide comparability, run before any percentile is used.
    for gate in (gate_saturation, gate_background_agreement, gate_flat_field):
        failure = gate(stats, role)
        if failure is not None:
            return {"verdict": VERDICT_REFUSED, "class_hash": digests.pop(), "role": role,
                    "n_members": len(members), "vmin": None, "vmax": None,
                    "refusal": failure, "gates_passed": [], "field_overlap": overlap,
                    "members": [m["dataset_id"] for m in members]}

    vmin, vmin_source = _pooled_vmin(stats)
    vmax, vmax_source = _pooled_vmax(stats)

    for failure in (
        gate_dynamic_range(vmin, vmax),
        gate_container_range(vmin, vmax, role),
        gate_anti_speck(planes, stats, vmax),
        gate_clip_floor(planes, stats, vmin, vmax),
        gate_clip_ceiling(planes, stats, vmin, vmax),
    ):
        if failure is not None:
            return {"verdict": VERDICT_REFUSED, "class_hash": digests.pop(), "role": role,
                    "n_members": len(members), "vmin": None, "vmax": None,
                    "refusal": failure, "gates_passed": [], "field_overlap": overlap,
                    "members": [m["dataset_id"] for m in members]}

    return {
        "verdict": VERDICT_PAIR,
        "class_hash": digests.pop(),
        "role": role,
        "n_members": len(members),
        "vmin": vmin, "vmax": vmax,
        "vmin_rule": f"minimum corner background over the class, from {vmin_source}",
        "vmax_rule": f"maximum per-member p{VMAX_PERCENTILE} over the class, from {vmax_source}",
        "vmin_source": vmin_source, "vmax_source": vmax_source,
        "per_member_corner_background": {m["dataset_id"]: m["corner_background"] for m in stats},
        "per_member_p99_9": {m["dataset_id"]: m["p99_9"] for m in stats},
        "refusal": None,
        "gates_passed": ["G1_saturation", "G2_background_agreement", "G3_flat_field",
                         "G4_dynamic_range", "R12_container_range", "G5_anti_speck",
                         "G6_clip_floor", "G7_clip_ceiling"],
        "members": [m["dataset_id"] for m in members],
        "field_overlap": overlap,
        "linear": True, "gamma_applied": "none", "norm_class": "Normalize",
        "units": "raw camera counts",
    }


def build_self_range(
    member: dict[str, Any], plane: np.ndarray, role: str
) -> dict[str, Any]:
    """The range for one panel from its own statistics, by the same six rules.

    Used for SOLO panels and for the members of a REFUSED class. The arithmetic
    is the class arithmetic applied to a class of one, which is why it needs no
    separate justification -- and why it must never be labelled PAIR.
    """
    stats = member["stats"]
    stats.setdefault("dataset_id", member["dataset_id"])
    vmin = float(stats["corner_background"])
    vmax = float(stats["p99_9"])
    refusal = (
        gate_dynamic_range(vmin, vmax)
        or gate_container_range(vmin, vmax, role)
        or gate_anti_speck([plane], [stats], vmax)
        or gate_clip_floor([plane], [stats], vmin, vmax)
    )
    return {
        "role": role, "vmin": vmin, "vmax": vmax,
        "vmin_rule": "own corner background",
        "vmax_rule": f"own p{VMAX_PERCENTILE}",
        "vmin_source": member["dataset_id"], "vmax_source": member["dataset_id"],
        "refusal": refusal,
        "linear": True, "gamma_applied": "none", "norm_class": "Normalize",
        "units": "raw camera counts",
    }


def check_shared_ranges(plan: list[dict[str, Any]], ranges: dict[str, dict[str, Any]]) -> list[str]:
    """Verify what the panels actually received, keyed on the acquisition class.

    Two clauses, and the second is the one that matters.

    First: read vmin and vmax back off each panel's own `Normalize` -- the object
    that will do the mapping -- rather than off the dict the limits came from,
    and require every shared-mode panel of a class to agree with the class range.
    Comparing a dict against itself is a check that cannot fail;
    `test_range_check_can_fail` drives mismatched limits through this function
    and requires it to raise.

    Second: recompute each panel's class key from its own record and require the
    digest to equal the class whose range it carries. Without this clause the
    check passes while a panel from the long-exposure group wears the
    short-exposure range, because the first clause only asks whether the panels
    agree with each other.
    """
    lines = []
    for class_hash in sorted({row["class_hash"] for row in plan}):
        rows = [r for r in plan if r["class_hash"] == class_hash]

        for row in rows:
            recomputed = class_digest(
                derive_class_key(row["flat_attributes"], row["channel_role"], row["source_lif"])
            )
            if recomputed != row["class_hash"]:
                raise AssertionError(
                    f"{row['dataset_id']} {row['channel_role']}: the panel carries class "
                    f"{row['class_hash']} but its own record hashes to {recomputed}. It would "
                    "wear a display range built for a different acquisition setting."
                )

        shared = [r for r in rows if r["contrast_mode"] == "shared"]
        if not shared:
            continue
        applied = {(round(r["norm"].vmin, 6), round(r["norm"].vmax, 6)) for r in shared}
        if len(applied) != 1:
            raise AssertionError(
                f"class {class_hash}: shared-mode panels carry {len(applied)} different display "
                f"ranges {sorted(applied)}. Comparison inside the class would be void."
            )
        got = applied.pop()
        expected = (round(ranges[class_hash]["vmin"], 6), round(ranges[class_hash]["vmax"], 6))
        if got != expected:
            raise AssertionError(
                f"class {class_hash}: shared panels use {got} but the class range is {expected}"
            )
        role = shared[0]["channel_role"]
        lines.append(
            f"  {class_hash} {role:<2} {len(shared):2d} shared panel(s), all at vmin "
            f"{got[0]:.1f} vmax {got[1]:.1f}, equal to the class range, and every key "
            "recomputes to this class"
        )
    return lines


def check_no_bf_shared(plan: list[dict[str, Any]]) -> list[str]:
    """R7/R8. Brightfield never shares a range, and no class mixes the two channels."""
    offenders = [r["dataset_id"] for r in plan
                 if r["channel_role"] == ROLE_BF and r["contrast_mode"] != "self"]
    if offenders:
        raise AssertionError(
            f"brightfield panels {offenders} carry a shared range. Brightfield is a locator: "
            "shading correction is off, its corner spread runs over 3x, and it reaches the "
            "container ceiling in this file, so no brightfield range supports comparing anything."
        )
    offenders = [r["dataset_id"] for r in plan
                 if r["channel_role"] == ROLE_BF and r["verdict"] != VERDICT_SOLO]
    if offenders:
        raise AssertionError(f"brightfield panels {offenders} carry a verdict other than SOLO")

    roles_by_class: dict[str, set[str]] = defaultdict(set)
    for row in plan:
        roles_by_class[row["class_hash"]].add(row["channel_role"])
    mixed = {h: sorted(r) for h, r in roles_by_class.items() if len(r) > 1}
    if mixed:
        raise AssertionError(
            f"acquisition class(es) {mixed} hold both channels. `channel_role`, exposure and "
            "emission are all inside the key, so the two channels must hash apart."
        )
    return [
        f"  {sum(1 for r in plan if r['channel_role'] == ROLE_BF)} brightfield panel(s), "
        "every one SOLO on its own statistics",
        f"  {len(roles_by_class)} acquisition class(es), none holding both channels",
    ]


def check_pair_integrity(plan: list[dict[str, Any]]) -> list[str]:
    """R5/R6. PAIR if and only if the range was pooled over two or more images.

    The invariant is about how many images the range came from -- `n_pooled` --
    and not about how large the acquisition class is. The two differ for
    brightfield, and the difference is real on this file rather than hypothetical:
    two series shot at identical settings share a brightfield class of two, and
    every brightfield panel still renders on its own statistics. So a brightfield
    SOLO panel sits in a class of two, honestly labelled.

    An earlier version asserted `SOLO` implies a class of one, which is true of
    fluorescence and false of brightfield, and it failed on exactly this case.
    Two brightfield panels of one class are then byte-identical outside
    `dataset_id`, and what stops them standing side by side is the verdict clause
    in `check_figure_set`, not this function.
    """
    for row in plan:
        n_pooled = row["n_pooled"]
        n_class = row["class_n_members"]
        shared = row["contrast_mode"] == "shared"
        if row["verdict"] == VERDICT_PAIR and not (n_pooled >= 2 and shared):
            raise AssertionError(
                f"{row['dataset_id']} {row['channel_role']} is labelled PAIR with a range pooled "
                f"over {n_pooled} image(s) and contrast_mode {row['contrast_mode']!r}. PAIR means "
                "the range came from at least two images."
            )
        if shared and row["verdict"] != VERDICT_PAIR:
            raise AssertionError(
                f"{row['dataset_id']} {row['channel_role']} carries a shared range under verdict "
                f"{row['verdict']}. Only PAIR shares."
            )
        if row["verdict"] == VERDICT_SOLO and n_pooled != 1:
            raise AssertionError(
                f"{row['dataset_id']} {row['channel_role']} is SOLO on a range pooled over "
                f"{n_pooled} images. SOLO means the range came from one image."
            )
        if (row["verdict"] == VERDICT_SOLO and row["channel_role"] == ROLE_FP
                and n_class != 1):
            raise AssertionError(
                f"{row['dataset_id']} is a SOLO fluorescence panel in a class of {n_class}. A "
                "fluorescence class of two or more is either PAIR or REFUSED."
            )
    return [
        f"  {sum(1 for r in plan if r['verdict'] == VERDICT_PAIR)} PAIR, "
        f"{sum(1 for r in plan if r['verdict'] == VERDICT_SOLO)} SOLO, "
        f"{sum(1 for r in plan if r['verdict'] == VERDICT_REFUSED)} REFUSED panel(s)",
        "  PAIR holds if and only if the range was pooled over >= 2 images",
        "  a SOLO fluorescence panel is always alone in its class; a SOLO brightfield panel "
        "need not be",
    ]


# --------------------------------------------------------------------------
# Filenames
# --------------------------------------------------------------------------
#
# Groups are separated by `__` and fields inside a group by `_`. The separator is
# load-bearing rather than cosmetic: a `dataset_id` contains single underscores,
# so a single-underscore scheme cannot be parsed back. Split on `__` first.

GROUP_SEPARATOR = "__"
FILENAME_TEMPLATE = (
    "<verdict>-<class8>__<dataset_id>__<CH>__m<mag>x_p<umpx>__v<vmin>-<vmax>.png"
)

# The shape of the two derived groups, as `panel_filename` writes them. Both are
# zero-padded to a fixed integer width so the tree sorts; the lower bound is the
# padding and there is no upper bound, so a genuinely large magnification still
# parses while a ragged short one does not.
_OPTICS_PATTERN = re.compile(r"m\d{3,}\.\d{3}x_p\d{2,}\.\d{4}")
_DISPLAY_PATTERN = re.compile(r"v\d{5,}-\d{5,}")

# What a `dataset_id` may look like inside a filename group. `\W` would allow the
# underscore, which is the one character the scheme cannot let float: groups are
# separated by `__` and fields inside a group by `_`, so a `__` anywhere in the id
# adds a group and a leading or trailing `_` makes the split ambiguous.
_DATASET_ID_PATTERN = re.compile(r"[0-9A-Za-z][0-9A-Za-z.\-]*(?:_[0-9A-Za-z.\-]+)*")


def check_dataset_id_token(dataset: str, context: str) -> str:
    """The `dataset_id` group, checked by the one rule both sides of the name use.

    `panel_filename` calls this before writing the group and
    `parse_panel_filename` calls it after reading the group back, so the producer
    and the parser cannot drift. Neither of them checked this field at all.

    The parser is the side where it matters. `check_figure_set` is invoked by a
    human on filenames a human supplies -- a hand-typed set, a renamed file, a
    list pasted from somewhere -- and it reads `dataset_id` to decide whether a
    set spanning two channels is one specimen. An empty group satisfies that
    clause: two forged panels of two different specimens both carry `dataset_id`
    `""`, the set collapses to one specimen and the clause passes it. Nothing
    downstream re-derives the id, so the empty string is the whole check.

    A pipeline-emitted name cannot reach here in a bad state -- `_ingest.slugify`
    returns None for an empty result and strips the edge underscores, and
    `_ingest.dataset_id` joins three non-empty slugs with single underscores -- so
    this guards the human path, which is the only path that assembles a figure.
    """
    if not isinstance(dataset, str) or not dataset:
        raise AssertionError(
            f"{context}: the dataset_id group is empty. An empty id makes every panel look like "
            "the same specimen, so a set spanning two channels passes the same-specimen clause "
            "whatever specimens it draws them from."
        )
    if GROUP_SEPARATOR in dataset:
        raise AssertionError(
            f"{context}: dataset_id {dataset!r} contains the group separator "
            f"{GROUP_SEPARATOR!r}, so it would add a group and the name would not parse back to "
            f"5. Expected {FILENAME_TEMPLATE}"
        )
    if dataset.startswith("_") or dataset.endswith("_"):
        raise AssertionError(
            f"{context}: dataset_id {dataset!r} starts or ends with an underscore, which makes "
            "the boundary between this group and the next ambiguous."
        )
    if not _DATASET_ID_PATTERN.fullmatch(dataset):
        raise AssertionError(
            f"{context}: dataset_id {dataset!r} holds a character the group may not carry. A "
            "path separator would turn the filename into a path and whitespace does not survive "
            "a round trip through a shell."
        )
    return dataset


def panel_filename(verdict: str, class8: str, dataset: str, role: str,
                   magnification: float, um_px: float, vmin: float, vmax: float) -> str:
    """Build one panel filename.

    Magnification and um/px come from the metadata, never from the nominal value
    in the series name -- the names disagree with the file by up to 18% on this
    batch. Both are zero-padded to two integer digits so a 2x panel sorts before
    a 10x one; ragged widths break the sort the whole scheme relies on.

    The printed range is what makes the comparability claim checkable from the
    name alone, with no README and no index. Two panels that agree on every group
    except `dataset_id` necessarily agree on magnification, um/px, exposure,
    numerical aperture and channel, because all of those sit inside the class key
    the digest covers. If a digest matches and a printed number differs, the
    digest is broken -- which is why `test_filename_is_a_redundant_check` exists.
    """
    if verdict not in (VERDICT_PAIR, VERDICT_SOLO, VERDICT_REFUSED):
        raise AssertionError(f"unknown verdict {verdict!r}")
    if role not in ROLES:
        raise AssertionError(f"unknown channel role {role!r}")
    if not re.fullmatch(r"[0-9a-f]{8}", class8):
        raise AssertionError(f"class digest {class8!r} is not 8 hex characters")
    check_dataset_id_token(dataset, "panel_filename")
    return (
        f"{verdict}-{class8}{GROUP_SEPARATOR}{dataset}{GROUP_SEPARATOR}{role}"
        f"{GROUP_SEPARATOR}m{magnification:07.3f}x_p{um_px:07.4f}"
        f"{GROUP_SEPARATOR}v{int(round(vmin)):05d}-{int(round(vmax)):05d}.png"
    )


def parse_panel_filename(name: str) -> dict[str, str]:
    """Split a panel filename back into its five groups, and check every one.

    Counting the groups was the whole of this function, and the count is the one
    property a forged name gets right by accident. Every field it returns is read
    by a caller that acts on it: `check_figure_set` groups on `channel_role` and
    reads `dataset_id` to decide whether a two-channel set is one specimen, and
    `run_pipeline` compares `class8` against the digest this run derives. An
    unchecked field is a decision made on a string nobody looked at.

    Two routes measured on the pre-check version, both of them through
    `check_figure_set`, which a human invokes on filenames a human supplies:

    A role token outside `ROLES` parses, so it becomes its own bucket in
    `by_role`. Two panels of ONE specimen in ONE channel, with one role token
    hand-edited to anything else, then read as two channels of one specimen: the
    same-specimen clause is satisfied, each bucket holds one entry so the skeleton
    clause compares nothing, and the verdict clause never counts past one. Two
    renderings of one embryo under two ranges pass as a two-channel figure.

    An empty `dataset_id` group parses to `""`, and two forged panels of two
    different specimens then agree on it, so a set spanning two channels passes the
    same-specimen clause. That clause is the HIGH 4 fix, and an empty string walks
    through it.

    The verdict token, the digest and the two derived groups are checked for the
    same reason: `panel_filename` refuses to write any of them malformed, so a
    malformed one arriving here did not come from this pipeline.
    """
    stem = name[:-4] if name.endswith(".png") else name
    groups = stem.split(GROUP_SEPARATOR)
    if len(groups) != 5:
        raise AssertionError(
            f"{name!r} has {len(groups)} group(s), not 5. Expected {FILENAME_TEMPLATE}"
        )
    verdict_class, dataset, role, optics, display = groups
    verdict, separator, class8 = verdict_class.partition("-")
    if not separator:
        raise AssertionError(
            f"{name!r}: the first group {verdict_class!r} carries no '-', so it holds no class "
            f"digest. Expected {FILENAME_TEMPLATE}"
        )
    if verdict not in (VERDICT_PAIR, VERDICT_SOLO, VERDICT_REFUSED):
        raise AssertionError(
            f"{name!r}: verdict {verdict!r} is not one of {(VERDICT_PAIR, VERDICT_SOLO, VERDICT_REFUSED)}. "
            "The verdict is the panel's comparability claim and callers act on it: PAIR is the "
            "only verdict under which two specimens may stand together."
        )
    if not re.fullmatch(r"[0-9a-f]{8}", class8):
        raise AssertionError(
            f"{name!r}: class digest {class8!r} is not 8 hex characters. `panel_filename` refuses "
            "to write one that is not, so this name did not come from this pipeline."
        )
    check_dataset_id_token(dataset, f"{name!r}")
    if role not in ROLES:
        raise AssertionError(
            f"{name!r}: channel role {role!r} is not one of {ROLES}. `check_figure_set` groups on "
            "this field, so an unknown role becomes a channel of its own: two panels of one "
            "specimen in one channel, with one role token edited, would read as one specimen in "
            "two channels and skip both the skeleton and the verdict clause."
        )
    if not _OPTICS_PATTERN.fullmatch(optics):
        raise AssertionError(
            f"{name!r}: optics group {optics!r} is not the zero-padded m<mag>x_p<umpx> shape. The "
            "padding is what makes the tree sort, and this group is compared for equality when a "
            "set is checked."
        )
    if not _DISPLAY_PATTERN.fullmatch(display):
        raise AssertionError(
            f"{name!r}: display group {display!r} is not the zero-padded v<vmin>-<vmax> shape. "
            "This group is the printed range, which is what makes the comparability claim "
            "checkable from the name alone."
        )
    return {"verdict": verdict, "class8": class8, "dataset_id": dataset,
            "channel_role": role, "optics": optics, "display": display, "filename": name}


def check_figure_set(filenames: list[str] | tuple[str, ...]) -> None:
    """Raise unless every panel in a candidate figure set may sit beside the others.

    The whole rule: group by channel; for every channel present, that channel's
    subset of filenames must be byte-identical outside the `dataset_id` group.
    Nothing else. No judgement, no domain knowledge, no reading a document.

    A size-1 subset passes the skeleton clause trivially, so one specimen's
    brightfield and fluorescence panels may sit together -- but only when they are
    one specimen, which is checked. The justification for that exemption has
    always been "one specimen in two channels"; the code never read the
    `dataset_id`, so a set spanning two channels was accepted whatever specimens
    it drew them from. Measured on the 40 panels this batch emits: 381 two-panel
    sets mixing two `dataset_id`s were accepted, 298 of them mixing two
    constructs. A human assembling "c03 fluorescence plus a brightfield locator"
    got a random-seed embryo at 1.889x standing in for the c03 embryo at 2.473x,
    and this was the only automated gate on the way to the figure. A set spanning
    more than one channel now requires a single `dataset_id`.

    Two specimens in any channel require identical verdict, identical class
    digest, identical magnification, identical um/px and identical printed range,
    because those are exactly the groups the rule compares. That is the PAIR case
    and it stays legal: it is one channel, so the same-specimen clause does not
    apply to it.

    The same-specimen clause also refuses a PAIR plus one PAIR member's OWN
    brightfield, and that refusal is deliberate. Measured on the 40 panels: of the
    20 three-panel sets the clause newly refuses, 18 draw a brightfield locator
    from a third unrelated specimen, and 2 are the image006/image007 fluorescence
    PAIR plus the brightfield of one of those two. The second shape looks
    legitimate and this function cannot certify it. Filenames carry no layout, no
    adjacency and no caption, so `{A_FP, B_FP, A_BF}` is the same input whether the
    human puts that brightfield under A or centres it under both, and centred under
    both it presents A's morphology and framing as the pair's. The exemption that
    admits a second channel is justified by there being exactly one specimen it can
    belong to; with two specimens present that justification is gone, and this
    function is being asked a question its input cannot answer.

    Nothing legitimate is lost, because the figure's two claims are each checkable
    on their own and both pass. `check_figure_set([A_FP, B_FP])` passes -- that is
    the PAIR. `check_figure_set([A_FP, A_BF])` passes -- that is one specimen in two
    channels. Run the set as those two calls and every claim the three-panel
    arrangement makes has been checked. What the single call would add is a
    blessing of an arrangement whose correctness depends on layout the call cannot
    see. `test_figure_set_rule` pins both halves of that decomposition.

    This is a checker and not an assembler. The module emits no montage, contact
    sheet, side-by-side, tiled overview or combined image of any kind. Figure
    assembly is a human step, run through this function.
    """
    if not filenames:
        raise AssertionError("check_figure_set got an empty set")
    parsed = [parse_panel_filename(n) for n in filenames]
    by_role: dict[str, list[dict[str, str]]] = defaultdict(list)
    for entry in parsed:
        by_role[entry["channel_role"]].append(entry)

    if len(by_role) > 1:
        specimens = sorted({e["dataset_id"] for e in parsed})
        if len(specimens) > 1:
            listing = "\n".join(
                f"    {e['dataset_id']:<44s} {e['channel_role']}   {e['filename']}"
                for e in sorted(parsed, key=lambda e: (e["dataset_id"], e["channel_role"]))
            )
            # Name which of the two shapes this is, because the remedy differs. A
            # second channel drawn from a specimen that contributes nothing else is
            # a locator for an embryo the figure does not show. A second channel
            # drawn from one of the specimens present is a locator for one of them,
            # and the set has no way to say which.
            by_specimen = {
                identity: sorted({e["channel_role"] for e in parsed
                                  if e["dataset_id"] == identity})
                for identity in specimens
            }
            partial = sorted(identity for identity, roles in by_specimen.items()
                             if len(roles) < len(by_role))
            diagnosis = (
                f"  {partial} contribute(s) only some of the {len(by_role)} channels, so the "
                "missing channel comes from another specimen and the panels present two embryos "
                "as one.\n"
                "  Decompose it instead: check the same-channel subset on its own, which is the "
                "PAIR case, and check each specimen's own channels on their own. Both calls pass "
                "for a legitimate figure, and together they cover every claim it makes. A single "
                "call cannot, because a filename carries no layout: this set is the same input "
                "whether the second channel sits under the specimen it belongs to or centred "
                "under both."
            )
            raise AssertionError(
                f"this set spans {len(by_role)} channels and {len(specimens)} specimens "
                f"{specimens}, so it is not one specimen in two channels. Only a single "
                "specimen may contribute a second channel; two specimens may only sit "
                f"together inside one channel, under PAIR.\n{listing}\n{diagnosis}"
            )

    for role, entries in sorted(by_role.items()):
        skeletons = {
            GROUP_SEPARATOR.join([
                f"{e['verdict']}-{e['class8']}", "<dataset_id>", e["channel_role"],
                e["optics"], e["display"],
            ]): e["filename"]
            for e in entries
        }
        if len(skeletons) > 1:
            listing = "\n".join(f"    {skeleton}   e.g. {example}"
                                for skeleton, example in sorted(skeletons.items()))
            raise AssertionError(
                f"the {role} panels in this set are not byte-identical outside the dataset_id "
                f"group, so they may not sit side by side. {len(skeletons)} distinct shapes:\n"
                f"{listing}\n"
                "  Each difference is an acquisition difference the panels would present as a "
                "biological one."
            )
        if len(entries) > 1 and entries[0]["verdict"] != VERDICT_PAIR:
            raise AssertionError(
                f"the set holds {len(entries)} {role} panels under verdict "
                f"{entries[0]['verdict']}. Only PAIR panels may sit beside a second specimen: "
                "SOLO has a range of its own and REFUSED has no shared range at all."
            )


# --------------------------------------------------------------------------
# Vocabulary and source checks
# --------------------------------------------------------------------------
#
# The banned tokens are assembled from fragments so that no banned literal
# appears anywhere in this file. A scanner that has to exclude the line holding
# its own pattern list is a scanner one edit away from excluding a real hit.

_ROLE_WORDS = tuple("".join(parts) for parts in (
    ("posi", "tive_con", "trol"), ("nega", "tive_con", "trol"), ("con", "trol"),
    ("des", "ign"), ("base", "line"), ("expec", "ted"), ("bet", "ter"), ("wor", "se"),
))
_EXPRESSION_WORDS = tuple("".join(parts) for parts in (
    ("GFP-posi", "tive"), ("gfp_posi", "tive"), ("express", "ing"), ("posi", "tive"),
))
_COMPARATIVE_WORDS = tuple("".join(parts) for parts in (
    ("brigh", "ter than"), ("fold chan", "ge"), ("fold-chan", "ge"),
))
_DELETION_TOKENS = tuple("".join(parts) for parts in (
    ("sh", "util.rm", "tree"), ("os.re", "move("), ("os.un", "link("),
    ("Path.un", "link"), (".un", "link("), ("rm -", "rf"), ("shu", "til.move("),
))


def check_vocabulary(strings: dict[str, str]) -> list[str]:
    """R16/R17. No role claim, no absolute expression call, no comparative claim.

    `strings` maps a label a human can act on -- a filename, a directory, a README
    field, a CSV cell -- to its text. Runs over generated output rather than over
    source, so this module may discuss a refusal in a comment while never writing
    one of these words into anything it emits.

    The reporter is mNeonGreen through a GFP cube at 525 nm emission in a
    yolk-rich specimen, the signal sits a small multiple of read noise above a
    large pedestal, and this file holds no fluorescence-negative specimen in
    either exposure group. The autofluorescence floor is therefore unmeasured and
    no absolute call is available. Roles are unconfirmed in the tracker and were
    had backwards once on this project.
    """
    hits: list[str] = []
    for label, text in sorted(strings.items()):
        lowered = str(text).lower()
        for banned in _ROLE_WORDS + _EXPRESSION_WORDS + _COMPARATIVE_WORDS:
            if banned.lower() in lowered:
                hits.append(f"    {label}: contains {banned!r}")
    if hits:
        raise AssertionError(
            "generated output claims a role, an absolute expression call or a comparison that "
            "this file does not support:\n" + "\n".join(hits)
        )
    return [
        f"  {len(strings)} generated string(s) scanned",
        f"  none contains any of {len(_ROLE_WORDS)} role word(s), "
        f"{len(_EXPRESSION_WORDS)} expression word(s) or "
        f"{len(_COMPARATIVE_WORDS)} comparative phrase(s)",
    ]


_ANNOTATION_TOKENS = tuple("".join(parts) for parts in (
    ("set_ti", "tle("), ("anno", "tate("), ("axh", "line("), ("axv", "line("),
    ("color", "bar("), ("ax.te", "xt("), ("set_xla", "bel("), ("set_yla", "bel("),
    ("leg", "end("), ("tight_lay", "out("),
))


def scan_source_for_deletion(source: str) -> list[str]:
    """R25. Return every deletion call found in a block of source."""
    return [token for token in _DELETION_TOKENS if token in source]


def scan_source_for_annotation(source: str) -> list[str]:
    """R21. Return every call that would burn annotation into a panel."""
    return [token for token in _ANNOTATION_TOKENS if token in source]


_PHOTOMETRIC_DIVISORS = (
    r"/\s*exposure", r"/\s*t_ms", r"/\s*magnification", r"/\s*mag\b",
    r"/\s*numerical_aperture", r"/\s*na\b", r"/\s*na_", r"/\s*um_px",
    r"/\s*pixel_size", r"\*\*\s*-2",
)


def gates_wired_into(source: str, function_name: str) -> list[str]:
    """Every `gate_*` name one function's body mentions, read from this file's source.

    Read from the source rather than from a list the wiring also reads. A tuple
    both sides import proves that the test and the code agree about the list; it
    does not prove that the code runs any member of it. Parsing the body of the
    function that decides the verdict is the only reading that does.

    Names rather than calls, because the stats gates are wired as a tuple the
    caller loops over -- `for gate in (gate_saturation, ...)` -- so they appear as
    bare loads, and only the range gates appear as calls.
    """
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return sorted({
                child.id for child in ast.walk(node)
                if isinstance(child, ast.Name) and child.id.startswith("gate_")
            })
    raise AssertionError(f"no function named {function_name} in the source")


def defined_gate_functions() -> list[str]:
    """Every `gate_*` function this module defines, read from the module namespace.

    Discovered rather than listed, and this is the side no edit to a list can
    shrink. `gates_wired_into` reads the wiring and `GATES_WITH_FIXTURES` lists
    the fixtures; comparing those two proves they agree about a set of names, and
    it cannot notice a name both of them dropped. Two edits shrink both at once
    -- delete a gate from the tuple in `build_class_range` and delete its name
    from `GATES_WITH_FIXTURES` -- and the two sides agree about a gate that no
    longer runs. Measured: doing exactly that to `gate_flat_field` left all 27
    self-tests green, including the one that calls `gate_flat_field` directly, and
    republished the class G3 refuses as `3842f445 FP n=2 PAIR vmin 1628 vmax
    2329` with two panels on disk, for a tally of 4 PAIR and 4 REFUSED. That is
    the original defect verbatim, reached by removing the gate from both lists
    rather than from one.

    A gate function that still exists and no longer reaches the verdict is
    visible here and in no other reading. Deleting the definition too gets past
    this function, and then the gate's own direct test raises `NameError` on the
    name it calls -- every one of the eight is named by some test -- so the cost
    of hiding a gate is a third edit that goes red somewhere else.

    A hand-maintained list that is also one side of its own completeness check
    cannot detect its own omissions.

    This function is deliberately NOT named `gate_something`: the predicate is the
    `gate_` prefix, so a helper wearing that prefix would discover itself and the
    fix would be an exclusion list. An exclusion list is the pattern this replaces.
    """
    return sorted(
        name for name, value in globals().items()
        if name.startswith("gate_")
        and inspect.isfunction(value)
        and getattr(value, "__module__", None) == __name__
    )


def scan_source_for_photometric_correction(source: str) -> list[str]:
    """R9/R10. Return every division by an optical field found in a block of source."""
    hits = []
    for pattern in _PHOTOMETRIC_DIVISORS:
        for match in re.finditer(pattern, source):
            line = source[:match.start()].count("\n") + 1
            hits.append(f"line {line}: {pattern}")
    return hits


# The functions that decide a pixel value or a display limit. R9 and R25 are
# asserted over exactly these, by name, rather than over the whole file. The
# photometric model comparison lives in `photometric_model_diagnostics`, which
# divides by magnification and by numerical aperture on purpose in order to
# refute both, and whose output reaches no panel: `build_class_range` and
# `build_self_range` take planes and records and return limits, and neither takes
# a diagnostic as an argument.
_VALUE_PATH_FUNCTIONS = (
    "measure_plane", "corner_medians", "largest_component_share", "clipped_fractions",
    "_pooled_vmin", "_pooled_vmax", "build_class_range", "build_self_range",
    "gate_saturation", "gate_background_agreement", "gate_flat_field",
    "gate_dynamic_range", "gate_anti_speck", "gate_clip_floor", "gate_container_range",
    "render_panel", "check_shared_ranges",
)


# --------------------------------------------------------------------------
# Reading the file
# --------------------------------------------------------------------------


def _load_readlif() -> Any:
    return _ingest._load_readlif()


def resolve_channel_roles(series: dict[str, Any], flat_by_channel: list[dict[str, str]]) -> dict[str, Any]:
    """Resolve BF and FP from the shutters, and require the names to agree. (R18)

    Which shutter was open is the mechanism. `TL_Shutter` is transmitted light
    and `IL_Shutter` is the incident-light path the fluorescence goes through, so
    the shutter state is the strongest role evidence the file carries. A series
    name, a display LUT name and a filename token are all naming conventions, and
    a rule built on one fails silently the first time an operator reorders the
    channel list: every intensity number downstream stays a number and becomes
    the wrong channel's number.

    `_ingest.classify_channels_generic` reads the composed channel names instead.
    It is an independent route to the same answer, so this asserts agreement and
    raises on a disagreement rather than picking a side.
    """
    from_shutter: dict[str, int] = {}
    problems: list[str] = []
    for index, attributes in enumerate(flat_by_channel):
        tl = str(attributes.get("TL_Shutter", "")).strip()
        il = str(attributes.get("IL_Shutter", "")).strip()
        open_paths = [name for name, value in (("TL", tl), ("IL", il))
                      if value not in ("", "0", "0.0")]
        if len(open_paths) != 1:
            problems.append(
                f"channel {index} records {len(open_paths)} open shutter(s) "
                f"(TL_Shutter={tl!r}, IL_Shutter={il!r})"
            )
            continue
        role = ROLE_BF if open_paths[0] == "TL" else ROLE_FP
        if role in from_shutter:
            problems.append(f"two channels claim the {role} role: {from_shutter[role]} and {index}")
        from_shutter[role] = index

    if problems or set(from_shutter) != set(ROLES):
        raise AssertionError(
            "channel roles are not resolvable from the shutters: "
            + "; ".join(problems or [f"resolved only {sorted(from_shutter)}"])
            + ". The module refuses to fall back on the series name or the LUT name."
        )

    from_names = classify_channels_generic(series["channel_names"], series["n_channels"])
    by_name = {ROLE_BF: from_names["bf_index"], ROLE_FP: from_names["fp_index"]}
    if from_names["confident"] and by_name != from_shutter:
        raise AssertionError(
            f"the shutters resolve channels as {from_shutter} and the channel names resolve them "
            f"as {by_name}. Two independent readings of the same file disagree, so this raises "
            "rather than picking one."
        )
    return {"roles": from_shutter, "name_agreement": from_names["confident"],
            "name_indices": by_name}


def _channel_blocks(image_element: Any) -> list[dict[str, str]]:
    """The de-duplicated `WideFieldChannelInfo` blocks, in channel order.

    The block repeats verbatim once per acquisition setting, and the first
    occurrence of each distinct `Channel` number describes the acquired data.
    """
    seen: set[str] = set()
    blocks: list[dict[str, str]] = []
    for node in image_element.iter("WideFieldChannelInfo"):
        channel_id = str(node.attrib.get("Channel", ""))
        if channel_id in seen:
            continue
        seen.add(channel_id)
        blocks.append(dict(node.attrib))
    return blocks


def read_lif_series(lif_path: Path) -> dict[str, Any]:
    """Read every series' metadata, roles and flattened attributes. Touches no pixels.

    Returns `probe`, `series` (one entry per series) and `handle`. The handle
    stays open because the caller reads frames from it; `readlif` holds byte
    offsets rather than buffers, so nothing large is resident.
    """
    lif_file_cls = _load_readlif()
    handle = lif_file_cls(str(lif_path))
    probe = probe_lif(lif_path)
    elements = [el for el in handle.xml_root.iter("Element")
                if el.find("./Data/Image") is not None]
    images = list(handle.get_iter_image())
    if len(elements) != len(images):
        raise AssertionError(
            f"{len(elements)} XML Element node(s) with image data but {len(images)} readable "
            "series. Metadata is attached by position, so a mismatch would silently give a "
            "series another series' acquisition settings."
        )

    entries: list[dict[str, Any]] = []
    for index, series in enumerate(probe["series"]):
        image_element = elements[index].find("./Data/Image")
        blocks = _channel_blocks(image_element)
        resolved = resolve_channel_roles(series, blocks)
        flat = flatten_image_attributes(image_element, resolved["roles"])
        parsed = parse_series_name(series["name"])
        entries.append({
            "series_index": index,
            "series_name": series["name"],
            "probe": series,
            "image": images[index],
            "flat": flat,
            "channel_index": resolved["roles"],
            "name_agreement": resolved["name_agreement"],
            "channel_blocks": blocks,
            "parsed_name": parsed,
            "magnification_from_name": parsed["magnification"],
        })
    return {"probe": probe, "series": entries, "handle": handle,
            "elements": elements, "n_series": len(entries)}


def tracker_date(compact: str | None) -> str | None:
    """Turn a `YYYYMMDD` path date into the `YYYY-MM-DD` the tracker records.

    The two formats have to stay separate. `dataset_id` uses the compact form,
    because that is the shape the curated tree already uses. `lookup_alias`
    filters on the tracker's own strings, and a compact date matches none of
    them: passing one narrows the candidate set to empty, every hint resolves to
    nothing, and the slug silently falls back to the series-name token. That is
    not a cosmetic failure. Two different constructs in this workbook share the
    alias `random` and are separated only by date, so an unscoped or wrongly
    scoped lookup is how a panel gets labelled with the wrong construct.
    """
    if not compact:
        return None
    digits = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", str(compact).strip())
    if digits:
        return "-".join(digits.groups())
    return str(compact).strip()


def resolve_construct(series_name: str, parsed_tracker: dict[str, Any],
                      date: str | None) -> dict[str, Any]:
    """Resolve a series-name hint to a construct through the tracker.

    `lookup_alias` resolves in tiers -- exact slug, then alias, then substring --
    and takes the strongest non-empty tier, which is what stops the `tbxta` hint
    matching the `hs_t3_tbxta` construct. On this batch the hints resolve on the
    alias tier: `c03` is a recorded alias of `noto16c03foxa2`, not a substring of
    its slug. Nothing about the mapping is hardcoded here, and a hint that
    resolves to nothing keeps a provisional slug and says so.

    `date` arrives in whichever form the caller has and is converted to the
    tracker's own format before the lookup.
    """
    hint = parse_series_name(series_name)["construct_hint"]
    if not hint:
        return {"hint": None, "slug": None, "construct_name": None, "tier": None,
                "warnings": ["the series name carries no construct hint"]}
    resolved = lookup_alias(parsed_tracker, hint, date=tracker_date(date))
    matches = resolved.get("matches") or []
    return {
        "hint": hint,
        "slug": resolved.get("slug"),
        "construct_name": matches[0]["construct_name"] if matches else None,
        "construct_key": matches[0]["construct_key"] if matches else None,
        "tier": resolved.get("tier"),
        "weaker_matches": resolved.get("weaker_matches") or [],
        "warnings": list(resolved.get("warnings") or []),
    }


def read_plane(entry: dict[str, Any], role: str) -> np.ndarray:
    """Read one channel of one series as a 2D array of raw counts.

    Every series in this file is a single optical plane, which the caller asserts
    before this is reached. There is nothing to project, nothing to select and no
    depth to extend.
    """
    channel = entry["channel_index"][role]
    frame = entry["image"].get_frame(z=0, t=0, c=int(channel), m=0)
    plane = np.asarray(frame)
    if plane.ndim != 2:
        raise AssertionError(
            f"{entry['series_name']} {role}: got a {plane.ndim}-dimensional frame. This module "
            "renders single planes only."
        )
    return plane


# --------------------------------------------------------------------------
# Why no photometric correction is applied
# --------------------------------------------------------------------------


def _fit_through_origin(observed: np.ndarray, predictor: np.ndarray) -> dict[str, Any]:
    """Least-squares fit of `y = a * x`, with R-squared and the residual spread.

    R-squared is taken against the mean of `y`, so a model that predicts worse
    than the mean scores negative. The residual spread is the ratio between the
    largest and smallest observed-over-predicted, which says how far the model
    leaves the data from a single scale factor.
    """
    denominator = float(np.sum(predictor * predictor))
    if denominator <= 0:
        return {"a": None, "r_squared": None, "residual_spread": None}
    a = float(np.sum(observed * predictor) / denominator)
    fitted = a * predictor
    residual = float(np.sum((observed - fitted) ** 2))
    total = float(np.sum((observed - observed.mean()) ** 2))
    r_squared = 1.0 - residual / total if total > 0 else None
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(fitted > 0, observed / fitted, np.nan)
    finite = ratio[np.isfinite(ratio) & (ratio > 0)]
    spread = float(finite.max() / finite.min()) if finite.size else None
    return {"a": a, "r_squared": r_squared, "residual_spread": spread}


def photometric_model_diagnostics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare every candidate optical correction against the measured signal.

    `rows` need `signal`, `magnification`, `numerical_aperture` and
    `exposure_ms`. Each model is fitted as `signal = a * predictor` and scored.

    This function divides by magnification and by numerical aperture on purpose,
    in order to refute both. Its output reaches no panel: `build_class_range` and
    `build_self_range` take planes and records and return limits, and neither
    accepts a diagnostic as an argument. `test_no_photometric_correction` asserts
    that no division by an optical field appears in any function on the value
    path, and this function is deliberately not on that list.

    The recorded numerical aperture is never a divisor anywhere else, while it
    stays inside the class key. That asymmetry is deliberate: the key partitions
    on it because its meaning is unconfirmed, and nothing corrects with it
    because the paired test below refutes it.
    """
    signal = np.array([r["signal"] for r in rows], dtype=np.float64)
    magnification = np.array([r["magnification"] for r in rows], dtype=np.float64)
    aperture = np.array([r["numerical_aperture"] for r in rows], dtype=np.float64)
    exposure = np.array([r["exposure_ms"] for r in rows], dtype=np.float64)

    inverse_square_magnification = 1.0 / (magnification * magnification)
    aperture_squared = aperture * aperture
    models = {
        "no optical term": np.ones_like(signal),
        "1/M^2": inverse_square_magnification,
        "NA^2": aperture_squared,
        "NA^2/M^2": aperture_squared * inverse_square_magnification,
        "t*NA^2/M^2": exposure * aperture_squared * inverse_square_magnification,
    }
    fits = {name: _fit_through_origin(signal, predictor) for name, predictor in models.items()}
    best = max((f["r_squared"] for f in fits.values() if f["r_squared"] is not None), default=None)
    return {
        "n_series": len(rows),
        "fits": fits,
        "best_r_squared": best,
        "verdict": (
            "no model beats the mean, so no correction factor is applied"
            if best is not None and best <= 0.0 else
            "at least one model beats the mean; a human must review before any correction"
        ),
        "members": [r["dataset_id"] for r in rows],
    }


def paired_aperture_test(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find pairs matched on magnification and exposure, and test the NA prediction.

    Two series that share magnification and exposure differ optically only in the
    recorded numerical aperture, so NA-squared predicts their intensity ratio. A
    pair whose observed ratio misses that prediction by a large factor is direct
    evidence that the recorded aperture is not a photometric quantity on this
    instrument.
    """
    pairs: list[dict[str, Any]] = []
    for i, left in enumerate(rows):
        for right in rows[i + 1:]:
            if left["magnification"] != right["magnification"]:
                continue
            if left["exposure_ms"] != right["exposure_ms"]:
                continue
            if left["numerical_aperture"] == right["numerical_aperture"]:
                continue
            predicted = ((left["numerical_aperture"] ** 2)
                         / (right["numerical_aperture"] ** 2))
            observed_signal = left["signal"] / right["signal"] if right["signal"] else None
            observed_background = (left["background"] / right["background"]
                                   if right["background"] else None)
            pairs.append({
                "left": left["dataset_id"], "right": right["dataset_id"],
                "magnification": left["magnification"],
                "exposure_ms": left["exposure_ms"],
                "numerical_aperture_left": left["numerical_aperture"],
                "numerical_aperture_right": right["numerical_aperture"],
                "predicted_ratio_from_aperture_squared": float(predicted),
                "observed_signal_ratio": observed_signal,
                "observed_background_ratio": observed_background,
                "prediction_miss_factor": (
                    float(predicted / observed_signal) if observed_signal else None
                ),
            })
    return pairs


def within_construct_spread(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Per construct, the measured signals and the ratio between the largest and smallest.

    Reported because it is the number that decides whether any magnitude claim is
    resolvable. When one construct's own spread across its own series exceeds the
    ratio between two constructs, no ordering of the constructs survives, and that
    holds before the exposure confound is counted at all.
    """
    by_construct: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_construct[row["construct_slug"] or "unresolved"].append(row)
    summary = {}
    for slug, members in sorted(by_construct.items()):
        signals = [m["signal"] for m in members]
        low, high = min(signals), max(signals)
        summary[slug] = {
            "n_series": len(members),
            "signals_above_background": [round(s, 1) for s in signals],
            "spread": float(high / low) if low > 0 else None,
            "exposures_ms": sorted({m["exposure_ms"] for m in members}),
        }
    return summary


def cross_construct_facts(rows: list[dict[str, Any]], classes: dict[str, Any]) -> dict[str, Any]:
    """The three measurements behind the unconditional cross-construct refusal.

    One: fluorescence exposure takes a small number of values and each one sits
    inside a single construct, so exposure is perfectly confounded with construct.
    Two: the sign of any comparison flips on whether the signal is normalised by
    exposure, which means the answer is not in the data. Three: at least one
    construct's own spread across its own series exceeds the ratio between the
    two arms, so no ordering survives even ignoring the first two.
    """
    exposure_to_constructs: dict[float, set[str]] = defaultdict(set)
    for row in rows:
        exposure_to_constructs[row["exposure_ms"]].add(row["construct_slug"] or "unresolved")
    confounded = all(len(c) == 1 for c in exposure_to_constructs.values())

    spanning = {
        digest: sorted(info["construct_slugs"])
        for digest, info in classes.items()
        if info["channel_role"] == ROLE_FP and len(info["construct_slugs"]) > 1
    }
    return {
        "n_fp_classes": sum(1 for i in classes.values() if i["channel_role"] == ROLE_FP),
        "n_fp_classes_spanning_two_constructs": len(spanning),
        "classes_spanning_two_constructs": spanning,
        "exposure_ms_to_constructs": {
            f"{exposure:.6g}": sorted(constructs)
            for exposure, constructs in sorted(exposure_to_constructs.items())
        },
        "exposure_perfectly_confounded_with_construct": bool(confounded),
        "cross_construct_comparison_available": bool(spanning) and not confounded,
    }


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------


def assert_single_plane(entry: dict[str, Any]) -> None:
    """R19. Refuse anything with a z axis, a time axis or a mosaic.

    Every series in this file is one optical plane. This module imports no
    projection, focus-window or extended-depth-of-field routine, and this is the
    assertion that keeps it that way if a future file arrives with a stack: the
    run stops instead of quietly rendering plane zero and calling it the series.
    """
    probe = entry["probe"]
    for axis, count in (("n_z", probe["n_z"]), ("n_t", probe["n_t"]),
                        ("n_mosaic", probe["n_mosaic"])):
        if int(count or 1) != 1:
            raise AssertionError(
                f"{entry['series_name']}: {axis} is {count}. This module renders single planes "
                "only. Rendering plane zero of a stack and labelling it the series would be a "
                "silent projection choice, so the run refuses instead."
            )


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def build_series_records(
    read: dict[str, Any], parsed_tracker: dict[str, Any], lif_path: Path, date: str | None
) -> list[dict[str, Any]]:
    """Turn every series into a record carrying its identity, optics and class keys."""
    records: list[dict[str, Any]] = []
    source_basename = lif_path.name
    for entry in read["series"]:
        assert_single_plane(entry)
        probe = entry["probe"]
        construct = resolve_construct(entry["series_name"], parsed_tracker, date)
        ingest_record = {
            "source_kind": "lif_series",
            "path": lif_path,
            "series_index": entry["series_index"],
            "series_name": entry["series_name"],
            "series_slug_source": entry["series_name"],
            "date": date,
            "construct_hint": construct["hint"],
        }
        identity = dataset_id(ingest_record, construct["slug"])

        blocks = entry["channel_blocks"]
        exposure_ms: dict[str, float | None] = {}
        emission_nm: dict[str, float | None] = {}
        cube: dict[str, str | None] = {}
        for role, index in entry["channel_index"].items():
            block = blocks[int(index)] if int(index) < len(blocks) else {}
            seconds = _float_or_none(block.get("ExposureTime"))
            exposure_ms[role] = None if seconds is None else seconds * 1e3
            emission_nm[role] = _float_or_none(block.get("EmissionWavelength"))
            cube[role] = str(block.get("FluoCubeName", "") or "").strip() or None

        keys = {role: derive_class_key(entry["flat"], role, source_basename) for role in ROLES}
        records.append({
            "source_kind": "lif_series",
            "measurement_safe": True,
            "series_index": entry["series_index"],
            "series_name": entry["series_name"],
            "dataset_id": identity["dataset_id"],
            "construct_slug": identity["construct_slug"],
            "construct": construct,
            "identity_warnings": identity["warnings"],
            "date": identity["date"],
            "source_lif": source_basename,
            "source_lif_path": str(lif_path),
            "flat_attributes": entry["flat"],
            "channel_index": entry["channel_index"],
            "name_agreement": entry["name_agreement"],
            "magnification": probe["magnification"],
            "magnification_from_name": entry["magnification_from_name"],
            "numerical_aperture": probe["numerical_aperture"],
            "objective_name": (probe["objective_name"] or "").strip() or None,
            "mic_zoom": probe["mic_zoom"],
            "pixel_size_um": probe["pixel_size_um"],
            "pixel_size_um_y": probe["pixel_size_um_y"],
            "n_z": probe["n_z"], "n_t": probe["n_t"], "n_mosaic": probe["n_mosaic"],
            "shape": probe["shape"], "dtype": probe["dtype"],
            "channel_names": probe["channel_names"],
            "exposure_ms": exposure_ms,
            "emission_nm": emission_nm,
            "fluo_cube": cube,
            "class_key": keys,
            "class_hash": {role: class_digest(keys[role]) for role in ROLES},
            "probe_warnings": list(probe["warnings"]),
            "image": entry["image"],
        })

    # Two series that resolve to one id would write to one directory under one set
    # of filenames, and the second would overwrite the first. `_ingest` has held
    # `find_dataset_id_collisions` all along and `discover_datasets` runs it over
    # its provisional ids; this module never reached that function, because it
    # builds ids itself from the series names in the `.lif` and renders straight
    # from those. So the check existed and no path this module takes ran it.
    #
    # It is reachable rather than hypothetical. `_ingest.slugify` reduces every run
    # of non-alphanumerics to one `_`, so the series named `c03-1` and the series
    # named `c03_1` produce the same slug, and `dataset_id` strips a duplicated
    # construct prefix, which collapses another pair of distinct names. The
    # overwrite would be silent: the same filename carries the same verdict, the
    # same digest and the same printed range, so nothing in the name, the index or
    # `COMPARABILITY.csv` would read differently. One specimen's panel would stand
    # under another specimen's id and every gate in this file would have passed.
    #
    # Placed here because it is the last point before a pixel is read: `render_batch`
    # partitions classes off these records and then opens planes.
    collisions = find_dataset_id_collisions([r["dataset_id"] for r in records])
    if collisions:
        listing = "\n".join(
            f"    {identity!r} <- series "
            + ", ".join(f"{records[i]['series_index']} {records[i]['series_name']!r}"
                        for i in positions)
            for identity, positions in sorted(collisions.items())
        )
        raise AssertionError(
            f"{len(collisions)} dataset id(s) in {source_basename} are produced by more than one "
            f"series:\n{listing}\n"
            "  Each pair would write to one directory under one set of filenames, and the second "
            "render would overwrite the first with no gate firing and no name reading "
            "differently. Rename the series or extend the id with the series index."
        )
    return records


def partition_classes(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Group every (series, role) into acquisition classes, before any pixel is read.

    Building a class requires exact key equality; nothing here compares within a
    tolerance. Two members of a class agree on every field the key covers, which
    is what makes the printed filename a redundant check on the digest.
    """
    classes: dict[str, dict[str, Any]] = {}
    for record in records:
        for role in ROLES:
            digest = record["class_hash"][role]
            info = classes.setdefault(digest, {
                "class_hash": digest, "channel_role": role,
                "members": [], "construct_slugs": set(),
                "class_key": record["class_key"][role],
            })
            if info["channel_role"] != role:
                raise AssertionError(
                    f"digest {digest} collides across channel roles "
                    f"{info['channel_role']} and {role}. The role is inside the key, so this "
                    "is a hash collision and the digest width must grow."
                )
            info["members"].append(record["dataset_id"])
            info["construct_slugs"].add(record["construct_slug"])
    for info in classes.values():
        info["n_members"] = len(info["members"])
        info["construct_slugs"] = sorted(s for s in info["construct_slugs"] if s)
    return classes


def _scale_bar_pixels(um_px: float) -> dict[str, float]:
    """The pixel width of a 100, 200 and 500 micrometre bar, so nobody re-derives them.

    No bar is drawn on any panel. A bar is annotation, and it is also a
    per-series magnification claim baked into pixels that cannot be corrected
    later. The numbers go in the README for whoever draws one by hand.
    """
    return {f"{length}um_bar_px": round(length / um_px, 1) for length in (100, 200, 500)}


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------


# The subtree names under the validation base that hold read-only inputs. Named
# once here and read by the driver, because two copies of this list is how the
# guard below came to be weaker in one file than in the other.
RAW_SUBTREE_NAMES = ("raw", "raw_lif")


def refuse_raw_tree_output(out_root: Path, raw_root: Path | None = None) -> str | None:
    """R25. Why an output root landing in a read-only input tree is refused, or None.

    Returns the message rather than raising, so both entry points print it and
    exit 2, and so a test drives every branch without a subprocess.

    Two clauses. The first used to be one clause written twice: it read
    `out_root.name == forbidden or forbidden in out_root.parts[-1:]`, and
    `parts[-1:]` IS the last component, which is `name`, so the second half tested
    what the first half had already tested and the `or` added nothing at all.
    `raw_lif` was refused and `raw_lif/2026-08-10_thunder` was accepted. Measured
    on a fake tree: one extra path component let a run write 8 panels, 4 READMEs,
    4 manifests and both COMPARABILITY files into an input tree. Every component
    is checked now, not the last one.

    Second: an output root inside a raw subtree is refused whatever its
    components are called, which is what catches a subtree reached under a name
    this list cannot predict -- a symlink, or a tree somebody renamed. Only
    subtrees that exist are compared, so the clause tests a real input tree
    rather than a path that merely spells one.

    Both paths resolve before either clause looks at them, so a `..` or a symlink
    cannot walk around the check. That is the same reason
    `assert_under_output_root` resolves: a `..` inside a path is a real path that
    text comparison accepts, and an agent on this pipeline destroyed a shared data
    directory that way. This filesystem has no snapshots and no trash.
    """
    resolved = out_root.resolve()
    for part in resolved.parts:
        if part in RAW_SUBTREE_NAMES:
            return (f"refusing to write into {resolved}: the path component {part!r} names a "
                    f"read-only input tree {RAW_SUBTREE_NAMES}. The raw trees are inputs.")
    if raw_root is not None:
        for name in RAW_SUBTREE_NAMES:
            subtree = raw_root / name
            if not subtree.is_dir():
                continue
            if resolved.is_relative_to(subtree.resolve()):
                return (f"refusing to write into {resolved}: it resolves inside the raw subtree "
                        f"{subtree.resolve()}, which is read-only input.")
    return None


def assert_under_output_root(path: Path, out_root: Path) -> Path:
    """R25. Every write resolves under the output root, or it does not happen.

    Resolved rather than compared as text, because a `..` inside a path is a real
    path that text comparison accepts: an agent on this pipeline destroyed a
    shared data directory by resolving one inside a nested directory. This
    filesystem has no snapshots and no trash.
    """
    resolved = path.resolve()
    root = out_root.resolve()
    if not (resolved == root or root in resolved.parents):
        raise AssertionError(
            f"refusing to write {resolved}: it resolves outside the output root {root}. "
            "The inputs are read-only and nothing outside the output root is ever written."
        )
    return resolved


def render_panel(plane: np.ndarray, role: str, display: dict[str, Any], path: Path,
                 out_root: Path) -> dict[str, Any]:
    """Write one panel: image pixels only, at exactly the source dimensions.

    No title, arrow, anterior or dorsal label, axis, colorbar, scale bar, legend
    or padding, and no resampling. A burned-in label cannot be corrected later,
    and a scale bar is both an annotation and a per-series magnification claim.
    Everything a caption needs is in the filename and the README.

    The limits are applied through the returned `Normalize`, so the object that
    mapped the pixels is the same object `check_shared_ranges` reads its limits
    from. Handing vmin and vmax to the writer instead would leave the check
    comparing a dict against itself.
    """
    assert_under_output_root(path, out_root)
    norm = Normalize(vmin=float(display["vmin"]), vmax=float(display["vmax"]), clip=False)
    if norm.__class__ is not Normalize:
        raise AssertionError("the panel must be mapped by a linear Normalize")
    width, height = save_panel(plane, norm, cmap_for(_CMAP_KEY[role]), path)
    if (width, height) != (plane.shape[1], plane.shape[0]):
        raise AssertionError(
            f"{path.name}: writer reported {width}x{height} for a "
            f"{plane.shape[1]}x{plane.shape[0]} source array"
        )
    return {"norm": norm, "written_width": width, "written_height": height}


def verify_png_dimensions(path: Path, expected: tuple[int, int]) -> tuple[int, int]:
    """Read the written PNG's IHDR back and require the source dimensions. (R14/R21)

    Reads the header off disk rather than trusting the writer's return value,
    because the claim being made is about the file a human will open.
    """
    with path.open("rb") as handle:
        header = handle.read(33)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise AssertionError(f"{path} is not a PNG with an IHDR chunk first")
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    if (width, height) != expected:
        raise AssertionError(
            f"{path.name} is {width}x{height} on disk but its source array is "
            f"{expected[0]}x{expected[1]}. A panel must carry the source pixels exactly."
        )
    return width, height


COMPARABILITY_COLUMNS = [
    "class_digest", "channel_role", "verdict", "n_members", "members",
    "construct_slugs", "vmin_counts", "vmax_counts", "magnification", "um_px",
    "exposure_ms", "numerical_aperture", "objective_name",
    "refusal_gate", "refusal_measured", "refusal_threshold", "refusal_reason",
    "field_overlap_ncc", "same_field_suspect", "may_sit_beside",
]


def write_comparability_index(rows: list[dict[str, Any]], out_root: Path) -> Path:
    """One row per acquisition class. The authoritative index.

    No column ranks, ratios or orders anything across classes, because no such
    comparison is available from this file. A panel on disk with no row here is
    stale; the run names orphans on stdout and never removes one.
    """
    path = assert_under_output_root(out_root / "COMPARABILITY.csv", out_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COMPARABILITY_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in COMPARABILITY_COLUMNS})
    return path


def _format_fits(diagnostics: dict[str, Any]) -> list[str]:
    lines = ["| model | fitted scale a | R-squared | residual spread |",
             "|---|---|---|---|"]
    for name, fit in diagnostics["fits"].items():
        scale = "n/a" if fit["a"] is None else f"{fit['a']:.6g}"
        r_squared = "n/a" if fit["r_squared"] is None else f"{fit['r_squared']:.3f}"
        spread = "n/a" if fit["residual_spread"] is None else f"{fit['residual_spread']:.1f}x"
        lines.append(f"| {name} | {scale} | {r_squared} | {spread} |")
    return lines


# --------------------------------------------------------------------------
# Per-dataset README
# --------------------------------------------------------------------------
#
# Five provenance tags, not two. [M] against [F] is the exact confusion that
# produced this project's stale pixel size, and [U] has to look different from
# [F]: a value that is present and unexplained is more dangerous than one that is
# absent.

TAG_LEGEND = {
    "[M]": "MEASURED from pixels in this run",
    "[F]": "FROM FILE, read from the Leica XML and verified against nothing",
    "[T]": "TRACKER, resolved through the experiment tracker",
    "[I]": "INFERRED by a stated rule in this pipeline",
    "[U]": "UNCONFIRMED, asserted nowhere reliable, never usable in a caption",
}

NOT_RECORDED_BY_INSTRUMENT = (
    "excitation power (WideFieldChannelInfo Intensity and IntensityMode carry no power; "
    "the field and aperture diaphragm values are placeholders)",
    "focus quality (measured from the pixels here instead, and only inside one class)",
    "time since mounting",
    "embryo identity, so two series can carry identical metadata and hold different specimens",
)


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "not recorded"
    if isinstance(value, float):
        return f"{value:.{digits}f}".rstrip("0").rstrip(".") if abs(value) < 1e6 else f"{value:.6g}"
    return str(value)


def build_panel_metadata(dataset: dict[str, Any]) -> dict[str, Any]:
    """The machine-authoritative record for one dataset directory."""
    return {
        "schema": "lif_panel_metadata_v1",
        "generated_utc": dataset["generated_utc"],
        "human_reviewed": False,
        "allowlist_signed_by": ALLOWLIST_SIGNED_BY,
        "pairing_rule": (
            "panels may sit side by side only if, per channel, their filenames are "
            "byte-identical outside the dataset_id group"
        ),
        "cross_construct_comparison_available_from_this_file": False,
        "identity": dataset["identity"],
        "construct_role": "unconfirmed",
        "geometry": dataset["geometry"],
        "optics": dataset["optics"],
        "acquisition": dataset["acquisition"],
        "display_range": dataset["display"],
        "measured_statistics": dataset["statistics"],
        "comparability": dataset["comparability"],
        "panels": dataset["panels"],
        "caption_kit": dataset["caption_kit"],
        "scale_bar": dataset["scale_bar"],
        "within_construct_spread": dataset["within_construct_spread"],
        "refusals": dataset["refusals"],
        "normalisation_decision": dataset["normalisation"],
        "not_established": dataset["not_established"],
        "provenance_tags": TAG_LEGEND,
        "reproduce": dataset["reproduce"],
        "mutation_tests": dataset["mutation_tests"],
    }


def render_readme(dataset: dict[str, Any]) -> str:  # noqa: C901 - one section per spec item
    """The same content as `panel_metadata.json`, for a human, in reading order.

    Order follows what somebody assembling a figure needs: may I use it, what do I
    write, what could still be wrong. Every section repeats the pairing rule's
    consequences for this dataset, so the fact survives a reader who opens one
    directory and never sees the tree root.
    """
    identity = dataset["identity"]
    optics = dataset["optics"]
    acquisition = dataset["acquisition"]
    comparability = dataset["comparability"]
    out: list[str] = []
    add = out.append

    add(f"# {identity['dataset_id']}")
    add("")
    add("## 1. STOP -- the pairing rule")
    add("")
    add("Panels may sit side by side only if, per channel, their filenames are")
    add("byte-identical outside the `dataset_id` group. Nothing else licenses a figure:")
    add("not this document, not a judgement, not a resemblance between two images.")
    add("")
    for role in ROLES:
        panel = dataset["by_role"].get(role)
        if panel is None:
            add(f"- **{role}**: no panel emitted. {dataset['withheld'].get(role, 'not selected')}")
            continue
        add(f"- **{role}**: verdict `{panel['verdict']}`, acquisition class "
            f"`{panel['class8']}`, {panel['class_n_members']} member(s) in that class.")
    add("")
    add("No acquisition class in this `.lif` contains two different constructs, so a")
    add("cross-construct brightness comparison is not available from this file in either")
    add("channel at any magnification.")
    add("")

    add("## 2. Identity")
    add("")
    add(f"- `dataset_id`: `{identity['dataset_id']}` [I]")
    add(f"- construct, verbatim from the tracker: `{identity['construct_name']}` [T]")
    add(f"- construct slug: `{identity['construct_slug']}` [T], matched on tracker tier "
        f"`{identity['construct_tier']}` from the series-name hint `{identity['construct_hint']}`")
    add(f"- source `.lif`: `{identity['source_lif_path']}` [M]")
    add(f"- source size: {identity['source_bytes']} bytes; sha256 `{identity['source_sha256']}` [M]")
    add(f"- series index {identity['series_index']}, series name as stored: "
        f"`{identity['series_name']}` [F]")
    add(f"- acquisition date: {identity['date']} [F]")
    add(f"- reader: {identity['reader']} {identity['reader_version']}; "
        f"git commit `{identity['git_commit']}` [M]")
    add("")
    nominal = optics["magnification_from_name"]
    add(f"Name against metadata: the series name implies "
        f"{f'{nominal:g}x' if nominal is not None else 'no magnification'} and the file records "
        f"{_fmt(optics['magnification'])}x -- {optics['name_agreement_verdict']}. Series names on")
    add("this batch are nominal and disagree with the file by up to 18%. The metadata")
    add("decides; the name is a cross-check.")
    add("")

    add("## 3. Role")
    add("")
    add("- `construct_role`: `unconfirmed` [U]")
    add("")
    add("The tracker does not record which construct is which arm of the experiment. That")
    add("assignment was had backwards once on this project, so no field, filename or")
    add("directory in this dataset asserts one.")
    add("")

    add("## 4. Geometry")
    add("")
    geometry = dataset["geometry"]
    add(f"- shape {tuple(geometry['shape'])}, dtype `{geometry['dtype']}` [M]")
    add(f"- `n_z` = {geometry['n_z']}, `n_t` = {geometry['n_t']}, "
        f"`n_mosaic` = {geometry['n_mosaic']}: a single optical plane [M]")
    add(f"- channel order and the source of each role: {geometry['role_source']} [F]")
    add(f"- `projection`: `{geometry['projection']}` [M]")
    add("")
    add("Maximum projection, extended depth of field and focus-window selection do not")
    add("apply to this data and were not run. This module imports none of them. An")
    add("out-of-focus series is withheld with its normalised focus score as the reason,")
    add("never rescued.")
    add("")

    add("## 5. Optics")
    add("")
    add(f"- magnification, from metadata: {_fmt(optics['magnification'])} [F]")
    add(f"- magnification, nominal from the series name: "
        f"{_fmt(optics['magnification_from_name'])} [I]")
    add(f"- um/px x: {_fmt(optics['pixel_size_um'], 6)}, y: "
        f"{_fmt(optics['pixel_size_um_y'], 6)} [F]")
    add(f"- numerical aperture: {_fmt(optics['numerical_aperture'], 6)} [F], and [U] on what it "
        "means photometrically")
    add(f"- objective name: `{optics['objective_name']}`, `ObjectiveNumber` "
        f"{optics['objective_number']} [F]")
    add(f"- `MicZoom`: {_fmt(optics['mic_zoom'])} [F]")
    add(f"- microscope model: {optics['microscope_model']}; software "
        f"{optics['software']} [F]")
    add(f"- sensor pixel size: {optics['sensor_pixel_size_um']} um [F]")
    add("")
    add(f"`ObjectiveNumber` is identical ({optics['objective_number']}) across all "
        f"{optics['n_series_in_file']} series in this file while `ObjectiveName` takes "
        f"{optics['n_objective_names']} values, so those names are the software's")
    add("zoom-dependent effective aperture on one physical lens, not several lenses.")
    add("")

    add("## 6. Acquisition -- the class key")
    add("")
    add("The key below is what the digest is taken over. It is printed verbatim as sorted")
    add("JSON so the digest is recomputable by hand.")
    add("")
    for role in ROLES:
        if role not in acquisition["class_key"]:
            continue
        add(f"### {role}, class `{acquisition['class_hash'][role]}`, "
            f"{acquisition['class_n_members'][role]} member(s)")
        add("")
        add("```json")
        add(json.dumps(acquisition["class_key"][role], indent=1, sort_keys=True))
        add("```")
        add("")
        members = acquisition["class_members"][role]
        add(f"Class members: {', '.join(f'`{m}`' for m in members)}")
        add("")
    add("### How the key was derived")
    add("")
    add(f"{acquisition['derivation']} [I]")
    add("")
    add(f"Allowlist, {len(ALLOWLIST_REASONS)} attribute(s), each with the human reason it")
    add("cannot change a pixel value:")
    add("")
    for path, reason in sorted(ALLOWLIST_REASONS.items()):
        add(f"- `{path}`")
        add(f"  - {reason}")
    add("")
    add(f"- `allowlist_signed_by`: "
        f"`{ALLOWLIST_SIGNED_BY or 'null -- NOBODY HAS SIGNED IT YET'}`")
    add("")
    add("### Per-channel settings")
    add("")
    for role in ROLES:
        settings = acquisition["per_role"].get(role, {})
        add(f"- **{role}**: exposure {_fmt(settings.get('exposure_ms'))} ms [F], "
            f"filter cube `{settings.get('fluo_cube')}` [F], emission "
            f"{_fmt(settings.get('emission_nm'))} nm [F], bit depth "
            f"{settings.get('bit_depth')} [F]")
    add("")
    add(f"- operative `TL_Light-Intensity`: {acquisition['tl_light_intensity']}, read from the "
        f"`{acquisition['tl_block_role']}` channel block [F]")
    add("")
    add("That block matters. `TL_Light-Intensity` is written on both channel blocks. On the")
    add("fluorescence block it reads a constant value across every series in this file, so")
    add("reading it there would certify constant transmitted illumination, which is false:")
    add(f"on the transmitted-light block it takes the values "
        f"{acquisition['tl_light_intensity_values']}.")
    add("")
    for name, value in sorted(acquisition["camera_settings"].items()):
        add(f"- `{name}`: {value} [F]")
    add("")
    add("### Not recorded by the instrument")
    add("")
    add("This block is mandatory, because its contents are the reason normalisation is")
    add("refused rather than attempted.")
    add("")
    for item in NOT_RECORDED_BY_INSTRUMENT:
        add(f"- {item}")
    add("")
    for name, value in sorted(acquisition["not_recorded_evidence"].items()):
        add(f"- `{name}`: {value} [F]")
    add("")
    add("The operator did change fluorescence exposure mid-batch and did reconfigure the")
    add("transmitted-light path more than once, which raises the prior that other")
    add("unrecorded settings also changed.")
    add("")

    add("## 7. Display range")
    add("")
    for role in ROLES:
        display = dataset["display"].get(role)
        if display is None:
            add(f"- **{role}**: no panel emitted. "
                f"{dataset['withheld'].get(role, 'not selected')}")
            continue
        add(f"### {role} -- verdict `{display['verdict']}`")
        add("")
        add(f"- vmin {display['vmin']:.1f}, vmax {display['vmax']:.1f}, in "
            f"{display['units']} [M]")
        add(f"- vmin rule: {display['vmin_rule']} [M]")
        add(f"- vmax rule: {display['vmax_rule']} [M]")
        for member, value in sorted(display.get("per_member_corner_background", {}).items()):
            add(f"  - corner background, `{member}`: {value:.1f} [M]")
        for member, value in sorted(display.get("per_member_p99_9", {}).items()):
            add(f"  - p{VMAX_PERCENTILE}, `{member}`: {value:.1f} [M]")
        add(f"- clipped low {display['clipped_low_fraction']:.4%} (G6 refuses above "
            f"{G6_MAX_CLIPPED_LOW:.0%}), clipped high "
            f"{display['clipped_high_fraction']:.4%} (G7 refuses above "
            f"{G7_MAX_CLIPPED_HIGH:.2%}) [M]")
        add(f"- `linear`: true, `gamma_applied`: none, `norm_class`: `Normalize`")
        add(f"- `range_readback_check`: {display['range_readback_check']}, read off the panel's "
            "own `Normalize`")
        add(f"- `autoscale_available`: false")
        add("")
        add("vmin sits at the class minimum corner background rather than at a median, so")
        add("every member's own background renders as visible dark grey rather than black.")
        add("That is deliberate: it leaves an acquisition or pedestal difference on the page")
        add("instead of absorbing it into the lookup table. Clipped-low is printed, never")
        add("hidden.")
        add("")
        add("Leica display fields for this series, recorded as provenance and **not used**:")
        add("")
        for name, value in sorted(display["ignored_leica_fields"].items()):
            add(f"- `{name}`: {value} [F]")
        add("")
        add(f"{display['distinct_white_values_in_batch']} of "
            f"{display['n_series_in_file']} series carry a distinct fluorescence `WhiteValue`,")
        add("and the variation runs opposite to the exposure difference, so honouring it would")
        add("partly cancel and hide the confound. That is also the quantified reason the")
        add("exported RGB TIFFs cannot carry a shared range.")
        add("")

    add("## 8. Measured image statistics")
    add("")
    add("Every gate's threshold is printed beside its measured value, so a passing gate")
    add("shows its margin.")
    add("")
    for role in ROLES:
        statistics = dataset["statistics"].get(role)
        if statistics is None:
            continue
        add(f"### {role}")
        add("")
        add("| statistic | value | gate threshold |")
        add("|---|---|---|")
        corners = ", ".join(f"{c:.1f}" for c in statistics["corner_medians"])
        add(f"| four corner medians | {corners} | |")
        add(f"| corner max/min | {statistics['corner_ratio']:.4f} | "
            f"G3 refuses above {G3_MAX_CORNER_RATIO} |")
        add(f"| `flat_field_suspect` | {statistics['flat_field_suspect']} | |")
        add(f"| corner background | {statistics['corner_background']:.1f} | |")
        add(f"| p50 | {statistics['p50']:.1f} | |")
        add(f"| p99 | {statistics['p99']:.1f} | |")
        add(f"| p{VMAX_PERCENTILE} | {statistics['p99_9']:.1f} | sets vmax |")
        add(f"| p99.99 | {statistics['p99_99']:.1f} | |")
        add(f"| max | {statistics['max']:.1f} | |")
        add(f"| pixels at or above 65000 | {statistics['pixels_at_or_above_65000']} | |")
        add(f"| pixels at the container ceiling | "
            f"{statistics['pixels_at_container_ceiling']} | |")
        add(f"| saturated fraction | {statistics['saturated_fraction']:.3e} | "
            f"G1 refuses above {G1_MAX_SATURATED_FRACTION:.0e} (fluorescence only) |")
        add(f"| signal above background | {statistics['signal_above_background']:.1f} | |")
        add(f"| `focus_score` raw | {statistics['focus_score_raw']:.1f} | "
            "never compared across classes |")
        add(f"| `focus_score` normalised | {_fmt(statistics['focus_score_normalised'], 6)} | "
            "the only comparable form |")
        speck = statistics.get("anti_speck", {})
        add(f"| `vmax_set_by_one_object` | {speck.get('set_by_one_object')} | "
            f"G5 refuses above {G5_MAX_SINGLE_OBJECT_SHARE:.0%} in one object |")
        add("")
    add("The raw focus score scales as contrast squared, so the exposure step across this")
    add("batch inflates it by roughly the square of the exposure ratio and the raw ranking")
    add("is an exposure ranking. Only the normalised score reaches a comparative field.")
    add("")

    add("## 9. Comparability verdict")
    add("")
    for role in ROLES:
        entry = comparability.get(role)
        if entry is None:
            continue
        add(f"### {role}")
        add("")
        beside = entry["may_sit_beside"]
        add(f"- `may_sit_beside`: {', '.join(f'`{d}`' for d in beside) if beside else 'none'}")
        add("- `must_not_be_compared_with`:")
        for item in entry["must_not_be_compared_with"]:
            add(f"  - `{item['dataset_id']}`: {item['reason']}")
        if entry["near_misses"]:
            add("- near misses, with their numbers:")
            for item in entry["near_misses"]:
                add(f"  - `{item['dataset_id']}`: {item['reason']}")
        if entry["refusal"]:
            refusal = entry["refusal"]
            add(f"- the gate that refused this class: `{refusal['gate']}`, measured "
                f"{_fmt(refusal['measured'], 6)} against threshold "
                f"{_fmt(refusal['threshold'], 6)}")
            add(f"  - {refusal['reason']}")
        add("")
    add("The authoritative index is `../COMPARABILITY.csv`.")
    add("")

    add("## 10. Panels here")
    add("")
    add("Mirrors `panel_metadata.json`, which is authoritative.")
    add("")
    add("| filename | channel | verdict | vmin | vmax | clip low | clip high | "
        "width x height | saturated fraction |")
    add("|---|---|---|---|---|---|---|---|---|")
    for panel in dataset["panels"]:
        add(f"| `{panel['filename']}` | {panel['channel_role']} | {panel['verdict']} | "
            f"{panel['vmin']} | {panel['vmax']} | {panel['clipped_low_fraction']:.4%} | "
            f"{panel['clipped_high_fraction']:.4%} | "
            f"{panel['width']} x {panel['height']} | "
            f"{panel['saturated_fraction']:.3e} |")
    add("")

    add("## 11. Caption kit")
    add("")
    for line in dataset["caption_kit"]["fields"]:
        add(f"- {line}")
    add("")
    add("One ready sentence, carrying no role claim and no comparative claim:")
    add("")
    add(f"> {dataset['caption_kit']['sentence']}")
    add("")

    add("## 12. Scale bar")
    add("")
    bar = dataset["scale_bar"]
    add(f"- um/px: {_fmt(bar['um_px'], 6)} [F]")
    add(f"- frame: {bar['frame_px']} px = {bar['frame_um']:.0f} um = {bar['frame_mm']:.2f} mm [I]")
    for length in (100, 200, 500):
        add(f"- a {length} um bar is {bar[f'{length}um_bar_px']} px wide [I]")
    add("")
    add("No bar is drawn on any panel. A bar is annotation, and it is also a per-series")
    add("magnification claim baked into pixels that cannot be corrected later. Draw one by")
    add("hand from the number above.")
    add("")

    add("## 13. Within-construct spread")
    add("")
    spread = dataset["within_construct_spread"]
    add(f"- construct `{spread['construct_slug']}`, {spread['n_series']} series")
    add(f"- signals above background: {spread['signals_above_background']} counts [M]")
    add(f"- spread: {_fmt(spread['spread'])}x [M]")
    add("")
    add(spread["interpretation"])
    add("")

    add("## 14. Refusals")
    add("")
    for refusal in dataset["refusals"]:
        add(f"### {refusal['name']}")
        add("")
        add(refusal["statement"])
        add("")
        for evidence in refusal["evidence"]:
            add(f"- {evidence}")
        add("")

    add("## 15. Normalisation decision")
    add("")
    add("Recorded per dataset so a later reader can see the decision was measured rather")
    add("than assumed, and can re-run it.")
    add("")
    normalisation = dataset["normalisation"]
    for line in _format_fits(normalisation["diagnostics"]):
        add(line)
    add("")
    add(f"Verdict: {normalisation['diagnostics']['verdict']}.")
    add("")
    if normalisation["paired_tests"]:
        add("Paired test, matched on magnification and exposure so the recorded aperture is")
        add("the only optical difference:")
        add("")
        for pair in normalisation["paired_tests"]:
            add(f"- `{pair['left']}` against `{pair['right']}`: magnification "
                f"{_fmt(pair['magnification'])}, exposure {_fmt(pair['exposure_ms'])} ms, "
                f"aperture {_fmt(pair['numerical_aperture_left'], 6)} against "
                f"{_fmt(pair['numerical_aperture_right'], 6)}. Aperture squared predicts a "
                f"{pair['predicted_ratio_from_aperture_squared']:.2f}x signal ratio; the "
                f"observed ratio is {_fmt(pair['observed_signal_ratio'])}x, and the observed "
                f"background ratio is {_fmt(pair['observed_background_ratio'])}x. The "
                f"prediction misses by {_fmt(pair['prediction_miss_factor'])}x.")
        add("")
    add("No division by exposure, by inverse square magnification, by aperture squared, by")
    add("their product, or by squared um/px is applied anywhere on the value path. Exposure")
    add("division is sound physics in isolation and is still refused here, because exposure")
    add("is perfectly confounded with construct in this batch and the two exposure groups")
    add("sit in different transmitted-light configurations.")
    add("")

    add("## 16. Not established")
    add("")
    for item in dataset["not_established"]:
        add(f"- {item}")
    add("")

    add("## 17. Provenance table")
    add("")
    add("| tag | meaning |")
    add("|---|---|")
    for tag, meaning in TAG_LEGEND.items():
        add(f"| `{tag}` | {meaning} |")
    add("")
    add("| field | value | tag |")
    add("|---|---|---|")
    for field, value, tag in dataset["provenance_table"]:
        add(f"| {field} | {value} | `{tag}` |")
    add("")

    add("## 18. Human review")
    add("")
    add("- `human_reviewed`: `false`")
    add("")
    add("Nothing in this directory has been reviewed by a person. No other field here")
    add("claims a review, an approval or a verification by anybody.")
    add("")

    add("## 19. Reproduce")
    add("")
    reproduce = dataset["reproduce"]
    add("```bash")
    for line in reproduce["commands"]:
        add(line)
    add("```")
    add("")
    add(f"- git commit: `{reproduce['git_commit']}` [M]")
    add(f"- input: `{reproduce['input']}`")
    add(f"- output root: `{reproduce['output_root']}`")
    add(f"- run timestamp: {reproduce['timestamp']}")
    add(f"- matplotlib backend: {reproduce['matplotlib_backend']}")
    add("")
    add(f"- {reproduce['write_assertion']}")
    add(f"- {reproduce['delete_assertion']}")
    add("")
    add("Checks that ran in this session, and what they observed:")
    add("")
    add("| check | mutated input | observed |")
    add("|---|---|---|")
    for test in dataset["mutation_tests"]:
        add(f"| {test['name']} | {test['mutation']} | {test['observed']} |")
    add("")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# Self tests
# --------------------------------------------------------------------------
#
# Every test that guards a refusal drives a mutated input through the gate and
# requires it to raise, then drives the honest input through and requires it to
# pass. A check that only ever sees good input is a check that cannot fail.


def _synthetic_stats(dataset: str, background: float, top: float,
                     corners: list[float] | None = None,
                     saturated_fraction: float = 0.0) -> dict[str, Any]:
    corners = corners or [background] * 4
    return {
        "dataset_id": dataset, "corner_background": background, "p99_9": top,
        "corner_medians": corners,
        "corner_ratio": max(corners) / min(corners),
        "flat_field_suspect": (max(corners) / min(corners)) > G3_MAX_CORNER_RATIO,
        "saturated_fraction": saturated_fraction, "p99": top * 0.9, "p50": background,
    }


def _synthetic_plane(background: float, top: float, size: int = 64,
                    seed: int = 7) -> np.ndarray:
    """A plane whose corners sit at `background` and whose bulk reaches `top`.

    Built so that the planted statistics and the planted pixels agree. An earlier
    version of these fixtures handed `build_class_range` a flat plane below the
    background it claimed, and G6 refused the class -- correctly. The gate was
    right and the fixture was wrong, which is the pleasant direction for that to
    happen in.
    """
    rng = np.random.default_rng(seed)
    plane = np.full((size, size), int(background) + 4, dtype=np.uint16)
    margin = max(1, size // 8)
    plane[:margin, :margin] = int(background)
    plane[:margin, -margin:] = int(background)
    plane[-margin:, :margin] = int(background)
    plane[-margin:, -margin:] = int(background)
    middle = slice(size // 4, 3 * size // 4)
    plane[middle, middle] = rng.integers(int(background) + 8, int(top) + 1,
                                         size=(size // 2, size // 2))
    return plane


def _synthetic_key(role: str, **overrides: Any) -> dict[str, Any]:
    key = {"schema": "lif_acquisition_class_v1", "source_lif": "test.lif",
           "channel_role": role}
    for path in _key_paths_for_role(role):
        key[path] = "constant"
    key.update(overrides)
    return key


def _synthetic_member(dataset: str, role: str, stats: dict[str, Any],
                      **key_overrides: Any) -> dict[str, Any]:
    key = _synthetic_key(role, **key_overrides)
    return {"dataset_id": dataset, "class_key": key, "class_hash": class_digest(key),
            "stats": stats}


def _corner_plane(size: int, field: int, corner: int,
                  block: tuple[int, int] | None = None, seed: int = 3) -> np.ndarray:
    """A plane with four agreeing corners at `corner` and a field at `field`.

    Separate from `_synthetic_plane` because two gates need the corners and the
    field to disagree on purpose: G6 needs a member whose corners read high and
    whose field sits below the class floor, which is a plane focused on the dish.
    """
    rng = np.random.default_rng(seed)
    plane = np.full((size, size), field, dtype=np.uint16)
    margin = max(1, int(size * CORNER_FRACTION))
    for rows, columns in ((slice(None, margin), slice(None, margin)),
                          (slice(None, margin), slice(-margin, None)),
                          (slice(-margin, None), slice(None, margin)),
                          (slice(-margin, None), slice(-margin, None))):
        plane[rows, columns] = corner
    if block is not None:
        low, high = block
        quarter = slice(size // 4, 3 * size // 4)
        plane[quarter, quarter] = rng.integers(low, high, size=(size // 2, size // 2))
    return plane


# Exactly the gates `_class_tripping` has a fixture for. This tuple is one of
# three readings of the same set, and it is the only hand-maintained one:
# `defined_gate_functions()` discovers the gates the module defines,
# `gates_wired_into` parses the ones `build_class_range` runs, and this lists the
# ones a fixture trips. The test requires all three to be the same set.
#
# Compared against the namespace and not only against the wiring. Comparing this
# tuple against the wiring alone is two hand-maintained readings checking each
# other, and a two-edit mutation shrinks both together: delete `gate_flat_field`
# from `build_class_range` and delete its name from here, and the check passes
# about a gate that no longer runs. The namespace does not shrink when either
# list does, which is why it is the side the test starts from.
GATES_WITH_FIXTURES = (
    "gate_anti_speck", "gate_background_agreement", "gate_clip_ceiling", "gate_clip_floor",
    "gate_container_range", "gate_dynamic_range", "gate_flat_field", "gate_saturation",
)


# The honest class every gate must stay quiet on, and the fixture the pooling
# rules are pinned against. Five members, because at two members the pooling
# rules cannot be distinguished from most of the ways of getting them wrong.
#
# `_pooled_vmax` takes the maximum per-member p99.9 and `_pooled_vmin` the
# minimum corner background. At n=2 the median IS the max, so a `max` replaced by
# a median returns the right answer on a two-member fixture and the test cannot
# see it; measured, that substitution left all 27 self-tests green while at n=3 it
# returned 2600.0 from a middling member where the rule requires 3142.0 from the
# brightest. The same blindness covers vmin from the other side: the old fixture
# put the minimum background on the LAST member, so reading `levels[-1]` instead
# of the minimum also returned the right answer.
#
# Both correct answers therefore sit on member index 1 -- interior, so neither
# first nor last picks it up -- and the five backgrounds and the five tops are
# each spread so that max, min, median, first and last are five DISTINCT values.
# `test_pooled_vmax_is_max_of_per_member` asserts that spread before it uses it,
# so a later edit that ties two of them together goes red instead of quietly
# costing the test its power. The member ORDER is load-bearing for the same
# reason: sorting this list would put the answers back on an end.
#
#   index  dataset     corner_background        p99_9                 seed
#   0      mid_low     1660  (first)            2300  (first)          21
#   1      bright      1642  (MINIMUM, correct) 3142  (MAXIMUM, correct) 22
#   2      middling    1680  (median)           2600  (median)          23
#   3      dim         1720  (max, wrong)       2100  (min, wrong)      24
#   4      warm        1700  (last)             2900  (last)            25
# The fourth column is a per-member plane seed. Without it every plane comes off
# one generator and `field_overlap` reports an NCC of 1.0 across all ten pairs --
# the honest class would be one field copied five times, which is the opposite of
# what a class of five specimens is. That measure flags rather than gates, so it
# changes no verdict, and a fixture that means something other than what it is
# named for is how a fixture stops testing what it claims.
_HONEST_MEMBERS = (
    ("mid_low", 1660, 2300, 21),
    ("bright", 1642, 3142, 22),
    ("middling", 1680, 2600, 23),
    ("dim", 1720, 2100, 24),
    ("warm", 1700, 2900, 25),
)


def _honest_class() -> tuple[list[dict[str, Any]], list[np.ndarray]]:
    """A five-member fluorescence class that trips no gate.

    Used twice: as the input the pooling rules are read off, and as the published
    PAIR whose `gates_passed` claim `test_every_gate_is_wired_into_the_verdict`
    compares against the gates that actually fired. Backgrounds run 1642 to 1720,
    a ratio of 1.0475 under G2's 1.5; every member's four corners agree, so G3 has
    nothing to say; and no plane carries a pixel above 3142, so G5 and G7 find
    nothing above the ceiling.
    """
    stats = [_synthetic_stats(name, background, top)
             for name, background, top, _ in _HONEST_MEMBERS]
    planes = [_synthetic_plane(background, top, seed=seed)
              for _, background, top, seed in _HONEST_MEMBERS]
    members = [_synthetic_member(s["dataset_id"], ROLE_FP, s) for s in stats]
    return members, planes


def _class_tripping(gate: str) -> tuple[list[dict[str, Any]], list[np.ndarray]]:
    """A two-member fluorescence class engineered to trip exactly one gate.

    Each fixture has to pass every gate the verdict runs before the one under
    test, or the assertion reads as a pass for the wrong reason. The order inside
    `build_class_range` is G1, G2, G3, then vmin/vmax, then G4, R12, G5, G6, G7.
    """
    if gate == "gate_saturation":
        stats = [_synthetic_stats("a", 1642, 3142, saturated_fraction=5e-4),
                 _synthetic_stats("b", 1649, 2900)]
        planes = [_synthetic_plane(1642, 3142), _synthetic_plane(1649, 2900)]
    elif gate == "gate_background_agreement":
        # 2600/1642 = 1.583, over the 1.5 limit.
        stats = [_synthetic_stats("a", 1642, 3142), _synthetic_stats("b", 2600, 3500)]
        planes = [_synthetic_plane(1642, 3142), _synthetic_plane(2600, 3500)]
    elif gate == "gate_flat_field":
        stats = [_synthetic_stats("a", 1642, 3142),
                 _synthetic_stats("b", 1649, 2900, corners=[1649, 1649, 1649, 1950])]
        planes = [_synthetic_plane(1642, 3142), _synthetic_plane(1649, 2900)]
    elif gate == "gate_dynamic_range":
        stats = [_synthetic_stats("a", 1642, 1660), _synthetic_stats("b", 1645, 1658)]
        planes = [_synthetic_plane(1642, 1660), _synthetic_plane(1645, 1658)]
    elif gate == "gate_container_range":
        stats = [_synthetic_stats("a", 1642, 62000), _synthetic_stats("b", 1649, 61000)]
        planes = [_synthetic_plane(1642, 62000), _synthetic_plane(1649, 61000)]
    elif gate == "gate_anti_speck":
        # One pasted object smaller than the top 0.1% of the frame, as in
        # test_anti_speck_gate_can_fire: a large one becomes the p99.9 bulk itself
        # and leaves the gate nothing above vmax to find.
        rng = np.random.default_rng(11)
        spread = rng.integers(1500, 1700, size=(1024, 1024)).astype(np.uint16)
        spread[200:600, 200:600] = rng.integers(2000, 3000, size=(400, 400))
        speck = spread.copy()
        speck[10:38, 10:38] = 9000
        quiet = rng.integers(1500, 1700, size=(1024, 1024)).astype(np.uint16)
        quiet[300:700, 300:700] = rng.integers(2000, 2600, size=(400, 400))
        planes = [speck, quiet]
        stats = [measure_plane(speck, ROLE_FP), measure_plane(quiet, ROLE_FP)]
        stats[0]["dataset_id"], stats[1]["dataset_id"] = "a", "b"
    elif gate == "gate_clip_floor":
        # A member whose corners read 3000 and whose field sits at 1500: the class
        # floor comes from the other member at 2500 and sends 96% of this one to
        # black. Its four corners agree, so G3 has nothing to say about it.
        dark = _corner_plane(256, field=1500, corner=3000)
        other = _corner_plane(256, field=2600, corner=2500, block=(2600, 3400))
        planes = [dark, other]
        stats = [measure_plane(dark, ROLE_FP), measure_plane(other, ROLE_FP)]
        stats[0]["dataset_id"], stats[1]["dataset_id"] = "a", "b"
    elif gate == "gate_clip_ceiling":
        # The planted p99.9 understates this plane's real top on purpose. That is
        # not a fixture bug: it is the exact input G7 sees when the ceiling does
        # not come from the maximum over the members, and the only route to that
        # input without mutating `_pooled_vmax` itself, which
        # `test_pooled_vmax_is_max_of_per_member` covers instead. The tail is
        # scattered rather than one object so G5 passes and G7 is what fires.
        rng = np.random.default_rng(5)
        tail = _corner_plane(512, field=1700, corner=1650)
        count = int(512 * 512 * 0.01)
        tail[rng.integers(0, 512, count), rng.integers(0, 512, count)] = 4000
        plain = _corner_plane(512, field=1700, corner=1655, block=(1700, 1900), seed=9)
        planes = [tail, plain]
        stats = [_synthetic_stats("a", 1650, 2000, corners=[1650] * 4),
                 _synthetic_stats("b", 1655, 1900, corners=[1655] * 4)]
    else:
        raise AssertionError(
            f"no fixture trips {gate}. It is wired into build_class_range, so add one: a gate "
            "with no fixture here is a gate whose wiring nothing tests."
        )
    members = [_synthetic_member(s["dataset_id"], ROLE_FP, s) for s in stats]
    return members, planes


def test_every_gate_is_wired_into_the_verdict() -> list[str]:
    """MUTATION. Every gate reaches the verdict, not merely the module.

    Each gate has a test that calls it directly, and every one of those stays
    green when the gate is removed from the wiring. Measured: deleting
    `gate_flat_field` from the first tuple in `build_class_range` left 24 of 24
    self-tests passing and turned the class G3 refuses into a published PAIR with
    panels on disk; deleting `gate_anti_speck` did the same to another class;
    deleting both tuples gave 4 PAIR and 0 REFUSED, still 24 of 24. So this drives
    a two-member class engineered to trip each gate through `build_class_range`
    itself and requires REFUSED, that gate's name in the refusal, and no range.

    Three readings of the same set, required equal, and the one the comparison
    starts from is the module namespace. Comparing the fixture tuple against the
    wiring is two hand-maintained lists checking each other: deleting
    `gate_flat_field` from `build_class_range` AND from `GATES_WITH_FIXTURES` --
    two edits -- left both lists agreeing and all 27 self-tests green, and
    republished the class G3 refuses as a PAIR with panels on disk. So
    `defined_gate_functions()` discovers the gates from `globals()`, and every
    discovered gate must be wired into the verdict and must have a fixture. A
    gate deleted from either list still exists in the namespace and fails here.

    A fourth clause reads the claim rather than the code. A published PAIR carries
    `gates_passed` into its manifest and its README, and that list is what a
    reader is told ran. The gate IDs collected from the fixtures above must be
    exactly the IDs that list names, so a gate cannot leave the wiring while the
    output still claims it passed.
    """
    source = Path(__file__).read_text()
    defined = defined_gate_functions()
    if not defined:
        raise AssertionError("this module defines no gate_* function at all")
    wired = gates_wired_into(source, "build_class_range")
    if not wired:
        raise AssertionError("build_class_range mentions no gate at all")

    not_wired = sorted(set(defined) - set(wired))
    if not_wired:
        raise AssertionError(
            f"{not_wired} are defined in this module and are not wired into "
            "build_class_range, so the classes they refuse are published instead. Every one of "
            "them still passes its own direct test, because a direct test calls the function and "
            "says nothing about whether the verdict does. Removing a gate from the wiring and "
            "from GATES_WITH_FIXTURES together does not hide it: this clause reads the namespace."
        )
    without_a_fixture = sorted(set(defined) - set(GATES_WITH_FIXTURES))
    if without_a_fixture:
        raise AssertionError(
            f"{without_a_fixture} are defined with no fixture in GATES_WITH_FIXTURES, so nothing "
            "drives a class through the verdict to see them fire. Add a branch to "
            "_class_tripping."
        )
    phantom_wiring = sorted(set(wired) - set(defined))
    if phantom_wiring:
        raise AssertionError(
            f"build_class_range mentions {phantom_wiring}, which this module does not define. "
            "The wiring names something that cannot run."
        )
    phantom_fixtures = sorted(set(GATES_WITH_FIXTURES) - set(defined))
    if phantom_fixtures:
        raise AssertionError(
            f"GATES_WITH_FIXTURES lists {phantom_fixtures}, which this module does not define. "
            "The tuple is stale, and a stale entry is a fixture nothing can exercise."
        )

    lines = [
        f"  {len(defined)} gate(s) defined in the module, read from the namespace; the same "
        f"{len(wired)} wired into build_class_range, read from the source; the same "
        f"{len(GATES_WITH_FIXTURES)} carrying a fixture"
    ]
    fired: dict[str, str] = {}
    for gate in defined:
        members, planes = _class_tripping(gate)
        outcome = build_class_range(members, planes, ROLE_FP)
        if outcome is None:
            raise AssertionError(f"the class built to trip {gate} came back as a singleton")
        if outcome["verdict"] != VERDICT_REFUSED:
            raise AssertionError(
                f"a class that trips {gate} came back {outcome['verdict']} with vmin "
                f"{outcome['vmin']} vmax {outcome['vmax']}. The gate is defined and not wired "
                "into the verdict, so its own test passes while the class is published."
            )
        refusal = outcome["refusal"]
        if refusal is None or not refusal["gate"].endswith(gate.removeprefix("gate_")):
            raise AssertionError(
                f"the class built to trip {gate} was refused by {refusal} instead. Another gate "
                "fired first, so this fixture does not test the gate it names."
            )
        if outcome["vmin"] is not None or outcome["vmax"] is not None:
            raise AssertionError(
                f"{gate} refused the class and a range came back anyway: vmin "
                f"{outcome['vmin']} vmax {outcome['vmax']}"
            )
        fired[gate] = refusal["gate"]
        lines.append(f"  {refusal['gate']:<26s} REFUSED, vmin None, measured "
                     f"{_fmt(refusal['measured'], 6)} against {_fmt(refusal['threshold'], 6)}")

    # The claim a published panel carries. `gates_passed` reaches the manifest and
    # the README, so it is what a reader is told ran, and it is a hand-written list
    # inside the PAIR return. Requiring it to name exactly the gates that fired
    # above ties the claim to the namespace: a gate cannot leave the wiring while
    # the output still says it passed, and it cannot be dropped from the claim
    # while it is still defined.
    honest = build_class_range(*_honest_class(), ROLE_FP)
    if honest is None or honest["verdict"] != VERDICT_PAIR:
        raise AssertionError(
            f"the honest two-member class did not come back PAIR: {honest}. Without a published "
            "PAIR there is no gates_passed claim to check."
        )
    claimed = set(honest["gates_passed"])
    observed = set(fired.values())
    if claimed != observed:
        raise AssertionError(
            f"a published PAIR claims gates_passed {sorted(claimed)} but the gates this module "
            f"defines and runs are {sorted(observed)}. Missing from the claim: "
            f"{sorted(observed - claimed)}. Claimed and not run: {sorted(claimed - observed)}. "
            "Every panel of that class carries the claim into its manifest and its README."
        )
    lines.append(
        f"  a published PAIR claims gates_passed {len(claimed)} gate(s), exactly the "
        f"{len(observed)} that fired above"
    )
    return lines


def test_pooled_vmax_is_max_of_per_member() -> list[str]:
    """MUTATION. The ceiling is the maximum over the members, and G7 says so.

    `_pooled_vmax` carries the one rule whose stated purpose is that a dim member
    must not clip a bright one, and it had no test. Inverting its `max` to `min`
    left all 24 self-tests green and shipped both panels of the only PAIR class on
    a ceiling 129 counts below the one the rule specifies. The mirror mutation on
    `_pooled_vmin` was already caught, so the hole was specific to vmax.

    Three halves now, and the third is the fixture checking itself.

    The first pins both pooling rules to the member they must come from, so either
    inversion goes red here. The second takes the honest class, puts the ceiling
    where the inversion would put it, and requires G7 to refuse it -- which is the
    half that closes the hole rather than only naming it.

    The third is what a two-member fixture could not do. This test used to run on
    two members, and at n=2 the median IS the maximum: replacing `max(tops, ...)`
    with `sorted(tops, ...)[len(tops) // 2]` returned 3142.0 from 'bright' anyway
    and left all 27 self-tests green, while at n=3 it returns 2600.0 from a
    middling member -- a dimmer member setting the ceiling, the exact harm
    `_pooled_vmax`'s docstring forbids and cites member count in forbidding. The
    mirror hole was on vmin: the old fixture put the minimum background on the
    last of two members, so reading the last member instead of the minimum also
    passed. Neither was live, because every class in this batch holds one or two
    members, and both were latent in a rule whose own justification contemplates
    more.

    So the fixture is five members with both correct answers on member index 1,
    and the third half asserts that max, min, median, first and last are five
    distinct values on each axis BEFORE reading the rules off it. Without that
    assertion a later edit could tie two of them together and cost this test its
    power silently, which is how the n=2 blindness arrived in the first place.
    """
    members, planes = _honest_class()
    stats = [m["stats"] for m in members]

    # The fixture discriminates, asserted before it is used. Five distinct values
    # per axis means the number that comes back names which selection produced it.
    for axis, field, correct in (("vmax", "p99_9", "maximum"),
                                 ("vmin", "corner_background", "minimum")):
        series = [s[field] for s in stats]
        ordered = sorted(series)
        selections = {
            "maximum": ordered[-1], "minimum": ordered[0],
            "median": ordered[len(ordered) // 2], "first": series[0], "last": series[-1],
        }
        if len(set(selections.values())) != len(selections):
            raise AssertionError(
                f"the {axis} fixture does not discriminate: {selections} holds a repeated value, "
                f"so at least two ways of choosing a {axis} return the same number and this test "
                "cannot tell them apart. Spread the five members' " + field + " again."
            )
        if selections[correct] not in (series[1], series[2], series[3]):
            raise AssertionError(
                f"the correct {axis} {selections[correct]} sits on an end of the member list, so "
                f"reading the first or the last member returns it. The {correct} must sit on an "
                "interior member."
            )

    top, top_source = _pooled_vmax(stats)
    if (top, top_source) != (3142.0, "bright"):
        raise AssertionError(
            f"_pooled_vmax returned {top} from {top_source!r}; the rule is the MAXIMUM per-member "
            "p99.9, which is 3142.0 from 'bright'. A minimum returns 2100.0 from 'dim', a median "
            "2600.0 from 'middling', the first member 2300.0 and the last 2900.0 -- each of them "
            "a dimmer member setting the ceiling, which is the harm the rule exists to prevent."
        )
    floor, floor_source = _pooled_vmin(stats)
    if (floor, floor_source) != (1642.0, "bright"):
        raise AssertionError(
            f"_pooled_vmin returned {floor} from {floor_source!r}; the rule is the MINIMUM corner "
            "background, which is 1642.0 from 'bright'. A maximum returns 1720.0 from 'dim', a "
            "median 1680.0, the first member 1660.0 and the last 1700.0."
        )

    honest = gate_clip_ceiling(planes, stats, floor, top)
    if honest is not None:
        raise AssertionError(f"G7 fired on the class ceiling the rule specifies: {honest}")

    # Every wrong way of choosing the ceiling, refused at run time. The clauses
    # above pin the rule; this one asks whether the gate still catches a ceiling
    # that came from somewhere else, and it now covers the median rather than only
    # the minimum, because the median is the substitution the two-member fixture
    # could not see.
    tops = [s["p99_9"] for s in stats]
    ordered = sorted(tops)
    refused = []
    for label, wrong in (("minimum", ordered[0]), ("median", ordered[len(ordered) // 2]),
                         ("first member", tops[0]), ("last member", tops[-1])):
        failure = gate_clip_ceiling(planes, stats, floor, wrong)
        if failure is None:
            raise AssertionError(
                f"G7 accepted a ceiling at {wrong}, the {label} per-member p99.9 rather than the "
                "maximum. Nothing else bounds the clipped-high fraction at run time, so that "
                "choice would publish the class."
            )
        refused.append((label, wrong, failure))
    return [
        f"  vmax {top:.0f} from {top_source!r}, the maximum; vmin {floor:.0f} from "
        f"{floor_source!r}, the minimum, over {len(stats)} members",
        f"  at the honest ceiling {top:.0f} G7 stays quiet, clipping "
        f"{clipped_fractions(planes[1], floor, top)['clipped_high_fraction']:.4%} at most",
    ] + [
        f"  ceiling from the {label:<13s} {wrong:6.0f} -> {failure['gate']} refuses, measured "
        f"{failure['measured']:.4%} against the {G7_MAX_CLIPPED_HIGH:.2%} limit"
        for label, wrong, failure in refused
    ]


def test_raw_tree_output_is_refused() -> list[str]:
    """MUTATION. An output root anywhere inside a read-only input tree refuses.

    The guard used to inspect only the last path component, so `raw_lif` refused
    and `raw_lif/2026-08-10_thunder` was accepted. Measured against a fake tree
    built the way this one is: the bypass wrote 8 panels, 4 READMEs, 4 manifests
    and both COMPARABILITY files into an input tree. A one-word typo in
    `--out-root` was enough.

    Every path here is under a FAKE raw tree in a temporary directory. Nothing in
    this test names the real one: the guard under test is the one that protects
    it, and a test that pointed at it to prove the point would be the accident it
    is meant to prevent.
    """
    import tempfile
    lines = []
    with tempfile.TemporaryDirectory() as temporary:
        fake = Path(temporary) / "agenticCRE-validation-fake"
        (fake / "raw" / "20260810").mkdir(parents=True)
        (fake / "raw_lif" / "2026-08-10_thunder").mkdir(parents=True)
        (fake / "post-processed").mkdir(parents=True)

        for candidate, why in (
            (fake / "raw_lif" / "2026-08-10_thunder", "the reproduced bypass, one component deep"),
            (fake / "raw_lif" / "2026-08-10_thunder" / "panels", "two components deep"),
            (fake / "raw_lif", "the subtree itself"),
            (fake / "raw", "the other subtree"),
            (fake / "raw" / "20260810", "a dated directory inside it"),
            (fake / "post-processed" / ".." / "raw_lif" / "x", "reached through a `..`"),
        ):
            refusal = refuse_raw_tree_output(candidate, fake)
            if refusal is None:
                raise AssertionError(
                    f"refuse_raw_tree_output accepted {candidate} ({why}). It resolves inside a "
                    "read-only input tree."
                )
            lines.append(f"  refused: {why}")

        for candidate, why in ((fake / "post-processed", "the output root itself"),
                               (fake / "post-processed" / "20260810_x_c03_1", "a dataset under it"),
                               (fake / "elsewhere", "a sibling that names no input tree")):
            if refuse_raw_tree_output(candidate, fake) is not None:
                raise AssertionError(
                    f"refuse_raw_tree_output refused {candidate} ({why}), which is a legitimate "
                    "output root. A guard that refuses everything is not a guard."
                )
            lines.append(f"  allowed: {why}")

        # The second clause, on a subtree reached under a name the list cannot
        # predict. `raw_lif` is a symlink to a directory with no telling name, so
        # the resolved output root carries no forbidden component and only the
        # raw-root clause can catch it.
        renamed = Path(temporary) / "thunder_inputs"
        renamed.mkdir()
        aliased = Path(temporary) / "aliased_base"
        aliased.mkdir()
        (aliased / "raw_lif").symlink_to(renamed)
        through_symlink = renamed / "2026-08-10"
        if any(part in RAW_SUBTREE_NAMES for part in through_symlink.resolve().parts):
            raise AssertionError("the symlink target still spells a raw subtree; the case is void")
        if refuse_raw_tree_output(through_symlink, aliased) is None:
            raise AssertionError(
                f"refuse_raw_tree_output accepted {through_symlink}, which resolves inside "
                f"{(aliased / 'raw_lif').resolve()}, a real input subtree reached under another "
                "name."
            )
        lines.append("  refused: a raw subtree reached through a symlink, by the raw-root clause")

        # And through main(), because a correct helper nothing calls is not a guard.
        # A placeholder .lif only has to exist: the refusal comes before any read,
        # so anything escaping the call below means the guard let the run start.
        import contextlib
        import io
        lif = fake / "raw_lif" / "2026-08-10_thunder" / "placeholder.lif"
        lif.write_bytes(b"")
        target = fake / "raw_lif" / "2026-08-10_thunder" / "panels"
        captured = io.StringIO()
        try:
            with contextlib.redirect_stdout(captured):
                code = main(["--lif", str(lif), "--out-root", str(target)])
        except Exception as error:  # noqa: BLE001 - any escape is the guard failing open
            raise AssertionError(
                f"main() did not refuse the output root {target}. It went on to open the .lif "
                f"and raised {type(error).__name__}: {error}. The refusal has to come before any "
                "work starts, because by the time a reader complains the directory has been made."
            ) from error
        if code != 2 or "refusing to write into" not in captured.getvalue():
            raise AssertionError(
                f"main() returned {code} for an output root inside raw_lif and printed "
                f"{captured.getvalue().strip()[:160]!r}"
            )
        wrote = sorted(p.name for p in (fake / "raw_lif").rglob("*")
                       if p.name != "placeholder.lif" and p.is_file())
        if wrote:
            raise AssertionError(f"main() left {wrote} inside the fake raw tree")
        lines.append("  main() exits 2 on the bypass and writes nothing into the fake raw tree")
    return lines


def test_green_lut_monotonic() -> list[str]:
    """The reused fluorescence ramp never decreases in luminance."""
    samples = GFP_CMAP(np.linspace(0.0, 1.0, 256))[:, :3]
    luminance = relative_luminance(samples)
    worst = float(np.diff(luminance).min())
    if worst < -1e-9:
        raise AssertionError(f"green LUT not monotonic in luminance: worst step {worst:+.6f}")
    return [
        f"  reused from 05_qc_render.py, luminance {luminance[0]:.4f} -> {luminance[-1]:.4f}",
        f"  smallest step {worst:+.2e}, monotonic OK",
    ]


def test_range_check_can_fail() -> list[str]:
    """MUTATION 6. `check_shared_ranges` rejects mismatched limits and a wrong class."""
    key = _synthetic_key(ROLE_FP)
    digest = class_digest(key)
    flat = {path: "constant" for path in _key_paths_for_role(ROLE_FP)}

    def row(dataset: str, vmin: float, vmax: float, **flat_overrides: Any) -> dict[str, Any]:
        merged = dict(flat)
        merged.update(flat_overrides)
        return {"class_hash": digest, "channel_role": ROLE_FP, "contrast_mode": "shared",
                "dataset_id": dataset, "norm": Normalize(vmin, vmax),
                "flat_attributes": merged, "source_lif": "test.lif"}

    ranges = {digest: {"vmin": 10.0, "vmax": 20.0}}
    check_shared_ranges([row("a", 10.0, 20.0), row("b", 10.0, 20.0)], ranges)

    try:
        check_shared_ranges([row("a", 10.0, 20.0), row("b", 100.0, 150.0)], ranges)
    except AssertionError as exc:
        first = str(exc).splitlines()[0]
    else:
        raise AssertionError("check_shared_ranges accepted two different ranges; it cannot fail")

    try:
        check_shared_ranges([row("a", 11.0, 20.0)], ranges)
    except AssertionError:
        pass
    else:
        raise AssertionError("check_shared_ranges accepted limits differing from the class range")

    # The second clause: the panel agrees with its sibling and belongs to another
    # class. Without this the check passes while a long-exposure panel wears a
    # short-exposure range.
    stolen = row("wrong_class", 10.0, 20.0)
    stolen["flat_attributes"] = dict(flat)
    stolen["flat_attributes"][_key_paths_for_role(ROLE_FP)[6]] = "0.9877111"
    try:
        check_shared_ranges([row("a", 10.0, 20.0), stolen], ranges)
    except AssertionError as exc:
        second = str(exc).splitlines()[0]
    else:
        raise AssertionError(
            "check_shared_ranges accepted a panel whose own key hashes to another class"
        )
    return [
        "  matching limits accepted",
        f"  two different ranges rejected: {first}",
        "  limits that drift from the class range rejected",
        f"  a panel wearing another class's range rejected: {second}",
    ]


def test_class_key_is_exact() -> list[str]:
    """MUTATION 2. Changing one aperture digit splits the class. No tolerance anywhere."""
    aperture_path = [p for p in _key_paths_for_role(ROLE_FP)
                     if p.endswith("@NumericalAperture")][0]
    magnification_path = [p for p in _key_paths_for_role(ROLE_FP)
                          if p.endswith("@Magnification")][0]
    base = _synthetic_key(ROLE_FP, **{aperture_path: "0.138989", magnification_path: "2.411"})
    same = _synthetic_key(ROLE_FP, **{aperture_path: "0.138989", magnification_path: "2.411"})
    if class_digest(base) != class_digest(same):
        raise AssertionError("two identical keys hashed differently")

    mutated = dict(base)
    mutated[aperture_path] = "0.138988"
    if class_digest(mutated) == class_digest(base):
        raise AssertionError(
            "changing the recorded aperture by one digit did not split the class; the key is "
            "not covering it"
        )
    near = dict(base)
    near[magnification_path] = "2.473"
    if class_digest(near) == class_digest(base):
        raise AssertionError("a 2.6% magnification difference did not split the class")

    # The role is inside the key, so the two channels cannot share a digest.
    if class_digest(_synthetic_key(ROLE_BF)) == class_digest(_synthetic_key(ROLE_FP)):
        raise AssertionError("the two channel roles hashed to the same class")
    return [
        f"  identical keys agree: {class_digest(base)}",
        f"  aperture 0.138989 -> 0.138988 splits: {class_digest(base)} -> "
        f"{class_digest(mutated)}",
        f"  magnification 2.411 -> 2.473 splits: {class_digest(near)}",
        "  the two channel roles never share a digest",
    ]


def test_range_cannot_span_two_classes() -> list[str]:
    """MUTATION 1. A foreign-exposure member in a class raises; no range is returned."""
    exposure_path = [p for p in _key_paths_for_role(ROLE_FP) if p.endswith("@ExposureTime")][0]
    planes = [_synthetic_plane(1642, 3142), _synthetic_plane(1649, 2900)]
    honest = [
        _synthetic_member("a", ROLE_FP, _synthetic_stats("a", 1642, 3142),
                          **{exposure_path: "0.17184"}),
        _synthetic_member("b", ROLE_FP, _synthetic_stats("b", 1649, 2900),
                          **{exposure_path: "0.17184"}),
    ]
    good = build_class_range(honest, planes, ROLE_FP)
    if good is None or good["verdict"] != VERDICT_PAIR:
        raise AssertionError(f"the honest class did not pair: {good}")

    intruder = _synthetic_member("long_exposure", ROLE_FP,
                                 _synthetic_stats("long_exposure", 2000, 5000),
                                 **{exposure_path: "0.9877111"})
    try:
        build_class_range(honest + [intruder], planes + [planes[0]], ROLE_FP)
    except AssertionError as exc:
        first = str(exc).splitlines()[0]
    else:
        raise AssertionError(
            "build_class_range accepted members from two acquisition classes and returned a "
            "range spanning them"
        )
    return [
        f"  honest class pairs at vmin {good['vmin']:.0f} vmax {good['vmax']:.0f}",
        f"  a member at another exposure raises: {first}",
    ]


def test_singleton_gets_no_class_range() -> list[str]:
    """R6. A class of one returns None, so no panel can wear a pooled label."""
    plane = _synthetic_plane(1500, 2500)
    member = _synthetic_member("only", ROLE_FP, _synthetic_stats("only", 1500, 2500))
    if build_class_range([member], [plane], ROLE_FP) is not None:
        raise AssertionError(
            "build_class_range returned a range for a class of one. A range pooled over one "
            "member would pass any equality test and mean nothing."
        )
    self_range = build_self_range(member, plane, ROLE_FP)
    if self_range["vmin"] != 1500 or self_range["vmax"] != 2500:
        raise AssertionError(f"the self range is not the member's own statistics: {self_range}")
    return [
        "  a class of one returns None rather than a pooled range",
        f"  it renders SOLO on its own limits {self_range['vmin']:.0f}-{self_range['vmax']:.0f}",
    ]


def test_autoscale_is_unreachable() -> list[str]:
    """MUTATION 4. Calling the autoscale path with a `.lif` record raises."""
    try:
        auto_display_range({"source_kind": "lif_series"}, 1.0, 99.0)
    except NotImplementedError as exc:
        message = str(exc).splitlines()[0]
    else:
        raise AssertionError(
            "auto_display_range returned a range for a .lif record. Per-image autoscale must "
            "not be reachable, not even behind a flag."
        )
    return [f"  raises NotImplementedError: {message[:96]}"]


def test_saturation_gate_can_fire() -> list[str]:
    """MUTATION 3. Clamping pixels to the ceiling refuses the class."""
    clean = [_synthetic_stats("a", 1642, 3142), _synthetic_stats("b", 1649, 2900)]
    if gate_saturation(clean, ROLE_FP) is not None:
        raise AssertionError("G1 fired on unsaturated members")
    mutated = [dict(clean[0]), dict(clean[1])]
    mutated[0]["saturated_fraction"] = 5e-4
    failure = gate_saturation(mutated, ROLE_FP)
    if failure is None:
        raise AssertionError("G1 accepted a member with pixels at the container ceiling")
    if gate_saturation(mutated, ROLE_BF) is not None:
        raise AssertionError("G1 fired on brightfield, which is exempt")
    return [
        f"  clean members pass, threshold {G1_MAX_SATURATED_FRACTION:.0e}",
        f"  a member at 5.0e-04 refuses: {failure['gate']}",
        "  brightfield is exempt and does not fire",
    ]


def test_background_gate_can_fire() -> list[str]:
    """G2. Mismatched exposure across members refuses the class."""
    clean = [_synthetic_stats("a", 1642, 3142), _synthetic_stats("b", 1649, 2900)]
    if gate_background_agreement(clean, ROLE_FP) is not None:
        raise AssertionError("G2 fired on members that agree on background")
    mutated = [clean[0], _synthetic_stats("b", 1649 * 2.0, 2900)]
    failure = gate_background_agreement(mutated, ROLE_FP)
    if failure is None:
        raise AssertionError("G2 accepted members whose background differs by 2x")
    return [
        f"  agreeing members pass at ratio "
        f"{max(s['corner_background'] for s in clean) / min(s['corner_background'] for s in clean):.4f}"
        f", threshold {G2_MAX_BACKGROUND_RATIO}",
        f"  a 2x background difference refuses: {failure['gate']} "
        f"measured {failure['measured']:.3f}",
    ]


def test_flat_field_gate_can_fire() -> list[str]:
    """MUTATION 2b. Adding counts to one corner refuses the class."""
    plane = np.full((256, 256), 1600, dtype=np.uint16)
    honest = measure_plane(plane, ROLE_FP)
    honest["dataset_id"] = "flat"
    if honest["flat_field_suspect"]:
        raise AssertionError("a uniform plane was called flat-field suspect")

    mutated_plane = plane.copy()
    mutated_plane[:26, :26] = 2100  # one corner, above the 1.10 limit
    mutated = measure_plane(mutated_plane, ROLE_FP)
    mutated["dataset_id"] = "vignetted"
    if not mutated["flat_field_suspect"]:
        raise AssertionError("adding 500 counts to one corner did not set flat_field_suspect")
    failure = gate_flat_field([honest, mutated], ROLE_FP)
    if failure is None:
        raise AssertionError("G3 accepted a member whose corners disagree by more than the limit")
    if gate_flat_field([honest, mutated], ROLE_BF) is not None:
        raise AssertionError("G3 fired on brightfield, which is exempt")
    return [
        f"  a uniform plane passes at corner ratio {honest['corner_ratio']:.4f}, "
        f"threshold {G3_MAX_CORNER_RATIO}",
        f"  one corner raised by 500 counts refuses: {failure['gate']} measured "
        f"{failure['measured']:.4f}",
        "  brightfield is exempt and does not fire",
    ]


def test_anti_speck_gate_can_fire() -> list[str]:
    """MUTATION 7. A small bright object that sets the ceiling refuses the class.

    The planted object has to be smaller than the top 0.1% of the frame. A large
    one does not test the gate at all: it becomes the p99.9 bulk itself, no pixel
    lies above vmax, and there is nothing for the gate to find. That is what a
    first version of this fixture did, and the gate was right to stay quiet. The
    real case on this file is debris of a few hundred pixels sitting several times
    above a p99.9 the specimen set.
    """
    size = 1024
    top_fraction_pixels = int(size * size * (100.0 - VMAX_PERCENTILE) / 100.0)
    rng = np.random.default_rng(11)
    spread = rng.integers(1500, 1700, size=(size, size)).astype(np.uint16)
    spread[200:600, 200:600] = rng.integers(2000, 3000, size=(400, 400))
    stats = measure_plane(spread, ROLE_FP)
    stats["dataset_id"] = "spread"
    honest = largest_component_share(spread, stats["p99_9"])
    if gate_anti_speck([spread], [stats], stats["p99_9"]) is not None:
        raise AssertionError("G5 fired on a plane whose bright pixels are spread over the field")

    side = 28  # 784 px, below the 1048-px top 0.1% of this frame
    mutated = spread.copy()
    mutated[10:10 + side, 10:10 + side] = 9000
    mutated_stats = measure_plane(mutated, ROLE_FP)
    mutated_stats["dataset_id"] = "speck"
    failure = gate_anti_speck([mutated], [mutated_stats], mutated_stats["p99_9"])
    if failure is None:
        raise AssertionError(
            f"G5 accepted a range whose ceiling rests on one pasted {side}x{side} object"
        )
    return [
        f"  the top {100.0 - VMAX_PERCENTILE:.1f}% of this frame is {top_fraction_pixels} pixels",
        f"  spread bright pixels pass: largest component holds "
        f"{honest['largest_share']:.1%} of {honest['n_above']} above-ceiling pixels, "
        f"limit {G5_MAX_SINGLE_OBJECT_SHARE:.0%}",
        f"  one {side}x{side} pasted object refuses: {failure['gate']} measured "
        f"{failure['measured']:.1%} in one component",
    ]


def test_dynamic_range_gate_never_widens() -> list[str]:
    """G4. A degenerate range is refused, not widened."""
    if gate_dynamic_range(1642.0, 3142.0) is not None:
        raise AssertionError("G4 fired on a healthy 1500-count span")
    for vmin, vmax, label in ((100.0, 100.0, "empty"), (100.0, 99.0, "inverted"),
                              (100.0, 120.0, "20 counts")):
        if gate_dynamic_range(vmin, vmax) is None:
            raise AssertionError(f"G4 accepted a {label} range {vmin}-{vmax}")
    return [
        f"  a 1500-count span passes, minimum {G4_MIN_SPAN_COUNTS} counts",
        "  empty, inverted and 20-count ranges all refuse rather than widening to vmin + 1",
    ]


def test_clip_and_container_gates_can_fire() -> list[str]:
    """G6 and R12. An upside-down range and a full-container range both refuse."""
    plane = np.full((128, 128), 1600, dtype=np.uint16)
    stats = measure_plane(plane, ROLE_FP)
    stats["dataset_id"] = "flat"
    if gate_clip_floor([plane], [stats], 1500.0, 3000.0) is not None:
        raise AssertionError("G6 fired on a range below the data")
    failure = gate_clip_floor([plane], [stats], 1700.0, 3000.0)
    if failure is None:
        raise AssertionError("G6 accepted a range sending every pixel to black")
    if gate_container_range(1642.0, 3142.0, ROLE_FP) is not None:
        raise AssertionError("R12 fired on a data-derived range")
    if gate_container_range(0.0, 65535.0, ROLE_FP) is None:
        raise AssertionError("R12 accepted a 0-65535 full-container range")
    return [
        f"  a range below the data passes, refuse limit {G6_MAX_CLIPPED_LOW:.0%} clipped low",
        f"  a range above every pixel refuses: {failure['gate']} measured "
        f"{failure['measured']:.0%}",
        "  a 0-65535 full-container range refuses",
    ]


def test_coverage_gate_can_fail() -> list[str]:
    """MUTATION. An attribute that varies and sits on neither list stops the run."""
    covered_path = _key_paths_for_role(ROLE_FP)[0]
    honest = diff_attributes([
        {covered_path: "2.411", "/Image@Constant": "1"},
        {covered_path: "2.473", "/Image@Constant": "1"},
    ])
    check_attribute_coverage(honest)

    mutated = diff_attributes([
        {covered_path: "2.411", "/Image@NewOperatorSetting": "on"},
        {covered_path: "2.473", "/Image@NewOperatorSetting": "off"},
    ])
    try:
        check_attribute_coverage(mutated)
    except AssertionError as exc:
        message = str(exc)
    else:
        raise AssertionError(
            "the coverage gate accepted an attribute that varies and sits on neither the key "
            "nor the allowlist. The next batch would silently merge two classes."
        )
    if "NewOperatorSetting" not in message:
        raise AssertionError("the coverage gate refused without naming the attribute")
    return [
        "  a diff whose varying attributes are all covered passes",
        "  an unknown varying attribute refuses and is named by path: "
        f"{message.splitlines()[0][:88]}",
    ]


def test_figure_set_rule() -> list[str]:
    """MUTATION 5. Mutating any group except `dataset_id` refuses the set."""
    pair_a = panel_filename(VERDICT_PAIR, "aaaaaaa1", "20260810_x_c03_1", ROLE_FP,
                            2.411, 2.6711, 1642, 3142)
    pair_b = panel_filename(VERDICT_PAIR, "aaaaaaa1", "20260810_x_c03_2", ROLE_FP,
                            2.411, 2.6711, 1642, 3142)
    solo_bf = panel_filename(VERDICT_SOLO, "bbbbbbb1", "20260810_x_c03_1", ROLE_BF,
                             2.411, 2.6711, 2100, 45000)
    check_figure_set([pair_a, pair_b])
    check_figure_set([pair_a, solo_bf])
    check_figure_set([pair_a])

    refused: list[tuple[str, str]] = []
    other_class = panel_filename(VERDICT_REFUSED, "aaaaaaa2", "20260810_x_c03_3", ROLE_FP,
                                 2.473, 2.6041, 1500, 2200)
    other_digest = panel_filename(VERDICT_PAIR, "aaaaaaa9", "20260810_x_c03_2", ROLE_FP,
                                  2.411, 2.6711, 1642, 3142)
    other_range = panel_filename(VERDICT_PAIR, "aaaaaaa1", "20260810_x_c03_2", ROLE_FP,
                                 2.411, 2.6711, 1642, 3999)
    other_optics = panel_filename(VERDICT_PAIR, "aaaaaaa1", "20260810_x_c03_2", ROLE_FP,
                                  2.473, 2.6041, 1642, 3142)
    two_solos = panel_filename(VERDICT_SOLO, "bbbbbbb1", "20260810_x_c03_2", ROLE_BF,
                               2.411, 2.6711, 2100, 45000)
    for label, candidate in (
        ("a different acquisition class", other_class),
        ("a mutated digest token", other_digest),
        ("a different printed range", other_range),
        ("a different magnification and um/px", other_optics),
    ):
        try:
            check_figure_set([pair_a, candidate])
        except AssertionError:
            refused.append((label, "refused"))
        else:
            raise AssertionError(f"check_figure_set accepted a set differing by {label}")

    # The two-channel exemption, on two specimens. This is the reviewer's exact
    # reproduction: the c03 fluorescence panel beside a random-seed brightfield
    # panel. The set is one panel per channel, so the skeleton clause never
    # compares anything and the verdict clause never counts past one, and before
    # the same-specimen clause existed this returned without raising. A human
    # assembling "c03 fluorescence plus a brightfield locator" got the locator of
    # a different embryo at a different magnification, blessed by the only
    # automated gate between the panels and the figure.
    foreign_bf = panel_filename(VERDICT_SOLO, "12848fe8", "20260810_randomseed_random_mounted",
                                ROLE_BF, 1.889, 3.4092, 3649, 26897)
    c03_fp = panel_filename(VERDICT_REFUSED, "3842f445", "20260810_noto16c03foxa2_c03_3",
                            ROLE_FP, 2.473, 2.6041, 1628, 2329)
    try:
        check_figure_set([c03_fp, foreign_bf])
    except AssertionError as exc:
        refused.append(("two channels from two specimens", str(exc).splitlines()[0][:60]))
    else:
        raise AssertionError(
            "check_figure_set accepted one specimen's fluorescence beside another specimen's "
            "brightfield. The size-1-subset exemption is justified as one specimen in two "
            "channels, so it has to check that it is one specimen."
        )
    own_bf = panel_filename(VERDICT_SOLO, "a3b0598e", "20260810_noto16c03foxa2_c03_3",
                            ROLE_BF, 2.473, 2.6041, 2896, 33158)
    check_figure_set([c03_fp, own_bf])

    # A PAIR plus one PAIR member's OWN brightfield. Refused, and the refusal is a
    # decision rather than a side effect, so it is pinned here with the
    # decomposition that replaces it. Measured on the 40 panels: the same-specimen
    # clause newly refuses 20 three-panel sets, 18 of which draw the brightfield
    # from a third unrelated specimen and 2 of which are this shape. This function
    # sees filenames and no layout, so the set is the same input whether the
    # brightfield sits under image006 or centred under both, and centred under both
    # it presents one embryo's morphology as the pair's.
    fp_006 = panel_filename(VERDICT_PAIR, "b5a01877", "20260810_tbxta_image006", ROLE_FP,
                            2.411, 2.6711, 1600, 2346)
    fp_007 = panel_filename(VERDICT_PAIR, "b5a01877", "20260810_tbxta_image007", ROLE_FP,
                            2.411, 2.6711, 1600, 2346)
    bf_006 = panel_filename(VERDICT_SOLO, "c1d2e3f4", "20260810_tbxta_image006", ROLE_BF,
                            2.411, 2.6711, 2915, 32760)
    try:
        check_figure_set([fp_006, fp_007, bf_006])
    except AssertionError as exc:
        refused.append(("a PAIR plus one member's own brightfield",
                        str(exc).splitlines()[0][:60]))
    else:
        raise AssertionError(
            "check_figure_set accepted a PAIR plus one PAIR member's own brightfield. The "
            "two-channel exemption is justified by there being exactly one specimen the second "
            "channel can belong to, and with two specimens present the set cannot say which of "
            "them this locator locates."
        )
    # Nothing legitimate is lost: both halves of the decomposition pass, and
    # together they carry every claim the three-panel arrangement makes.
    check_figure_set([fp_006, fp_007])
    check_figure_set([fp_006, bf_006])
    check_figure_set([fp_007, panel_filename(VERDICT_SOLO, "c1d2e3f4",
                                             "20260810_tbxta_image007", ROLE_BF,
                                             2.411, 2.6711, 2930, 32827)])

    # Two SOLO panels of the same class are byte-identical outside dataset_id, so
    # the skeleton clause passes and the verdict clause is what refuses them. This
    # case is real on this file: two series with identical settings share a
    # brightfield digest, and neither may stand beside the other.
    try:
        check_figure_set([solo_bf, two_solos])
    except AssertionError as exc:
        refused.append(("two SOLO panels of one class", str(exc).splitlines()[0][:60]))
    else:
        raise AssertionError(
            "check_figure_set accepted two SOLO panels side by side. Each carries its own "
            "range, so the pair is not a comparison."
        )
    return (
        ["  legal: the two PAIR siblings; one specimen's two channels; a single panel",
         "  legal: the c03 fluorescence panel beside that same specimen's own brightfield",
         "  legal: the PAIR alone, and each PAIR member beside its own brightfield -- the "
         "decomposition that replaces the refused three-panel set"]
        + [f"  refused: {label}" for label, _ in refused]
    )


def test_filename_is_a_redundant_check() -> list[str]:
    """The digest covers every other printed field, so the name checks itself.

    Magnification, um/px, exposure, aperture and channel are all inside the class
    key, and vmin and vmax derive from the class, so two panels carrying the same
    verdict and digest must agree on every remaining group. A file pair that
    matches on digest and differs on a printed number means the digest is broken,
    and this asserts the implication rather than trusting it.
    """
    magnification_path = [p for p in _key_paths_for_role(ROLE_FP)
                          if p.endswith("@Magnification")][0]
    length_path = [p for p in _key_paths_for_role(ROLE_FP)
                   if p.endswith("(DimID=1)@Length")][0]
    left = _synthetic_key(ROLE_FP, **{magnification_path: "2.411", length_path: "5.4704e-003"})
    right = _synthetic_key(ROLE_FP, **{magnification_path: "2.411", length_path: "5.4704e-003"})
    if class_digest(left) != class_digest(right):
        raise AssertionError("two keys agreeing on every field hashed differently")
    for path, value in ((magnification_path, "2.473"), (length_path, "5.3333e-003")):
        mutated = dict(left)
        mutated[path] = value
        if class_digest(mutated) == class_digest(left):
            raise AssertionError(
                f"{path} is a printed field that does not change the digest, so the filename is "
                "not a redundant check on itself"
            )
    return [
        "  magnification and lateral length both sit inside the digest",
        "  so two panels sharing a digest cannot print different optics",
    ]


def test_panel_filename_round_trip() -> list[str]:
    """MUTATION. Every field survives `panel_filename` -> `parse_panel_filename`.

    The redundant-check test above asserts what the digest covers and never calls
    the parser, so the parser was unasserted: it counted the five groups and
    returned the rest as opaque strings. `check_figure_set` then decided on those
    strings, and it is invoked by a human on filenames a human supplies.

    Three parts. Every field of a built name comes back unchanged, over a table of
    realistic and adversarial ids. `panel_filename` refuses to build a name from an
    id that could not be parsed back. And a forged name is refused rather than
    parsed, including the two forgeries that reached `check_figure_set`'s
    same-specimen clause and satisfied it.
    """
    optics = (2.411, 2.6711)
    round_tripped = []
    for dataset in (
        "20260810_noto16c03foxa2_c03_3",          # the real shape
        "20260810_tbxta_image006",
        "20260810_hst3tbxta_hs_t3_mounted_6_3x_002",  # the longest in this batch
        "a",                                      # one character
        "20260810",                               # digits only, no underscore
        "x_1",                                    # minimal multi-field id
        "Pos0",                                   # a Micro-Manager folder name
        "plate-2.a_pos01",                        # a dash and a dot
    ):
        for verdict in (VERDICT_PAIR, VERDICT_SOLO, VERDICT_REFUSED):
            for role in ROLES:
                for magnification, um_px in (optics, (10.0, 0.5), (1.889, 3.4092)):
                    for vmin, vmax in ((0, 65535), (1642, 3142), (99999, 100000)):
                        name = panel_filename(verdict, "3842f445", dataset, role,
                                              magnification, um_px, vmin, vmax)
                        got = parse_panel_filename(name)
                        expected = {
                            "verdict": verdict, "class8": "3842f445",
                            "dataset_id": dataset, "channel_role": role, "filename": name,
                        }
                        for field, want in expected.items():
                            if got[field] != want:
                                raise AssertionError(
                                    f"{name!r}: {field} came back {got[field]!r}, not {want!r}. "
                                    "The name is the tree's contract and the parser is what "
                                    "reads it."
                                )
                        rebuilt = GROUP_SEPARATOR.join([
                            f"{got['verdict']}-{got['class8']}", got["dataset_id"],
                            got["channel_role"], got["optics"], got["display"]]) + ".png"
                        if rebuilt != name:
                            raise AssertionError(
                                f"reassembling the parsed groups gave {rebuilt!r}, not {name!r}. "
                                "A field was dropped or rewritten in transit."
                            )
                        round_tripped.append(name)

    refused_to_build = []
    for label, dataset in (
        ("an empty id", ""),
        ("an id holding the group separator", "20260810_tbxta__image006"),
        ("a leading underscore", "_20260810_tbxta_image006"),
        ("a trailing underscore", "20260810_tbxta_image006_"),
        ("a path separator", "20260810_tbxta/image006"),
        ("whitespace", "20260810 tbxta image006"),
    ):
        try:
            panel_filename(VERDICT_SOLO, "3842f445", dataset, ROLE_FP, 2.411, 2.6711, 1642, 3142)
        except AssertionError:
            refused_to_build.append(label)
        else:
            raise AssertionError(
                f"panel_filename built a name from {label} ({dataset!r}). The id is a filename "
                "group, so a name it cannot parse back is a name whose specimen nobody can read."
            )

    good = panel_filename(VERDICT_PAIR, "3842f445", "20260810_tbxta_image006", ROLE_FP,
                          2.411, 2.6711, 1642, 3142)
    refused_to_parse = []
    for label, forged in (
        ("an empty dataset_id group", good.replace("__20260810_tbxta_image006__", "____")),
        ("a role token outside ROLES", good.replace("__FP__", "__XX__")),
        ("an unknown verdict token", good.replace("PAIR-", "GOOD-")),
        ("a lowercase verdict", good.replace("PAIR-", "pair-")),
        ("a digest that is not 8 hex", good.replace("3842f445", "3842f44")),
        ("no separator in the first group", good.replace("PAIR-3842f445", "PAIR3842f445")),
        ("a ragged magnification", good.replace("m002.411x", "m2.411x")),
        ("a ragged printed range", good.replace("v01642-03142", "v1642-3142")),
    ):
        try:
            parse_panel_filename(forged)
        except AssertionError:
            refused_to_parse.append(label)
        else:
            raise AssertionError(
                f"parse_panel_filename accepted {label}: {forged!r}. Every field it returns is "
                "acted on by a caller, and check_figure_set is invoked on names a human types."
            )

    # The two forgeries that reached the same-specimen clause and satisfied it.
    # Both are one call away from a figure, because check_figure_set is the only
    # automated gate a human passes a hand-assembled set through.
    one_specimen_one_channel = [
        panel_filename(VERDICT_SOLO, "aaaaaaa1", "20260810_tbxta_image006", ROLE_FP,
                       2.411, 2.6711, 1642, 3142),
        panel_filename(VERDICT_SOLO, "aaaaaaa2", "20260810_tbxta_image006", ROLE_FP,
                       2.411, 2.6711, 1700, 2900).replace("__FP__", "__XX__"),
    ]
    two_specimens_no_id = [
        panel_filename(VERDICT_SOLO, "aaaaaaa1", "20260810_tbxta_image006", ROLE_FP,
                       2.411, 2.6711, 1642, 3142).replace("__20260810_tbxta_image006__", "____"),
        panel_filename(VERDICT_SOLO, "bbbbbbb1", "20260810_tbxta_image007", ROLE_BF,
                       2.411, 2.6711, 2915, 32760).replace("__20260810_tbxta_image007__", "____"),
    ]
    refused_sets = []
    for label, forged_set in (
        ("one specimen twice in one channel, one role token edited", one_specimen_one_channel),
        ("two specimens with their ids blanked out", two_specimens_no_id),
    ):
        try:
            check_figure_set(forged_set)
        except AssertionError:
            refused_sets.append(label)
        else:
            raise AssertionError(
                f"check_figure_set accepted {label}. The same-specimen clause reads dataset_id "
                "and buckets on channel_role, so it decides on whatever those two fields say."
            )

    return [
        f"  {len(round_tripped)} built name(s) parsed back with every field unchanged, over "
        "8 dataset_id(s) including a one-character id, a Micro-Manager folder name and the "
        "longest id in this batch",
        f"  panel_filename refuses to build from: {', '.join(refused_to_build)}",
        f"  parse_panel_filename refuses: {', '.join(refused_to_parse)}",
        f"  check_figure_set refuses: {'; '.join(refused_sets)}",
    ]


def _series_entry(index: int, series_name: str) -> dict[str, Any]:
    """One `read["series"]` entry, carrying only what `build_series_records` reads."""
    return {
        "series_index": index, "series_name": series_name, "flat": {},
        "channel_blocks": [{"ExposureTime": "0.17184", "EmissionWavelength": "525",
                            "FluoCubeName": "GFP"}],
        "channel_index": {ROLE_FP: 0, ROLE_BF: 0},
        "name_agreement": {}, "magnification_from_name": None, "image": None,
        "probe": {"magnification": 2.411, "numerical_aperture": 0.07,
                  "objective_name": "N PLAN 2.5x", "mic_zoom": 1.0,
                  "pixel_size_um": 2.6711, "pixel_size_um_y": 2.6711,
                  "n_z": 1, "n_t": 1, "n_mosaic": 1, "shape": (2048, 2048),
                  "dtype": "uint16", "channel_names": ["FP", "BF"], "warnings": []},
    }


def test_two_series_cannot_share_one_dataset_id() -> list[str]:
    """MUTATION. Two series resolving to one id stop the run before a pixel is read.

    `_ingest.find_dataset_id_collisions` has existed all along and
    `discover_datasets` runs it over its provisional ids. This module reached
    neither: it builds ids itself from the series names inside the `.lif` and
    renders from those, so the function was present, correct and on no path this
    module takes. A check nothing calls is a check that cannot fail.

    The collision is reachable rather than hypothetical, and this drives the real
    route. `_ingest.slugify` reduces every run of non-alphanumerics to one `_`, so
    the series named `c03-1`, `c03_1` and `c03 1` all produce the dataset id
    `20260810_c03_1`. Measured below.

    What the overwrite would look like: one output directory, one set of filenames,
    the second render replacing the first. Same verdict, same digest, same printed
    range, so the name reads identically, the index reads identically and
    `COMPARABILITY.csv` reads identically. One specimen's panel would stand under
    another specimen's id with every gate in this file passed.
    """
    tracker: dict[str, Any] = {"constructs": []}
    colliding = ["c03-1", "c03_1", "c03 1"]
    ids = []
    for name in colliding:
        read = {"series": [_series_entry(0, name)]}
        records = build_series_records(read, tracker, Path("test.lif"), "20260810")
        ids.append(records[0]["dataset_id"])
    if len(set(ids)) != 1:
        raise AssertionError(
            f"the fixture no longer collides: {colliding} gave {ids}. This test needs two series "
            "names that resolve to one id, or it asserts nothing."
        )

    read = {"series": [_series_entry(i, name) for i, name in enumerate(colliding[:2])]}
    try:
        build_series_records(read, tracker, Path("test.lif"), "20260810")
    except AssertionError as exc:
        refusal = str(exc).splitlines()[0]
    else:
        raise AssertionError(
            f"build_series_records accepted two series that both resolve to {ids[0]!r}. The second "
            "render would overwrite the first silently: same directory, same filename, same "
            "verdict, same digest, same printed range."
        )

    distinct = {"series": [_series_entry(0, "c03-1"), _series_entry(1, "c02-1")]}
    records = build_series_records(distinct, tracker, Path("test.lif"), "20260810")
    if len({r["dataset_id"] for r in records}) != 2:
        raise AssertionError("two distinct series names did not give two distinct ids")

    return [
        f"  {colliding} all resolve to {ids[0]!r}: slugify reduces every run of "
        "non-alphanumerics to one underscore",
        f"  two of them in one file refuse: {refusal}",
        f"  two distinct series names pass, giving "
        f"{sorted(r['dataset_id'] for r in records)}",
    ]


def test_no_deletion_anywhere_in_source() -> list[str]:
    """R25. No deletion call exists in this module, and the scanner can find one."""
    source = Path(__file__).read_text()
    found = scan_source_for_deletion(source)
    if found:
        raise AssertionError(
            f"this module contains deletion call(s) {found}. Nothing is ever removed: this "
            "filesystem has no snapshots and no trash, and an agent on this pipeline destroyed "
            "a shared data directory once. Overwriting this module's own output is the only "
            "mutation permitted."
        )
    planted = "def bad(p):\n    " + "sh" + "util.rm" + "tree(p)\n"
    if not scan_source_for_deletion(planted):
        raise AssertionError("the deletion scanner missed a planted call; it cannot fail")
    return [
        f"  {len(_DELETION_TOKENS)} deletion pattern(s) scanned over {len(source)} characters, "
        "none present",
        "  a planted call in synthetic source is found, so the scanner can fail",
    ]


def test_no_photometric_correction() -> list[str]:
    """R9/R10. No division by an optical field on the value path, and the scanner can fail."""
    module = sys.modules[__name__]
    checked = []
    for name in _VALUE_PATH_FUNCTIONS:
        function = getattr(module, name, None)
        if function is None:
            raise AssertionError(f"{name} is on the value path list and does not exist")
        source = inspect.getsource(function)
        hits = scan_source_for_photometric_correction(source)
        if hits:
            raise AssertionError(
                f"{name} divides by an optical field: {hits}. Every candidate model predicts "
                "worse than the mean on this batch, and the file holds no calibration series, "
                "so no correction factor is validatable even in principle."
            )
        checked.append(name)
    planted = "def bad(signal, magnification):\n    return signal / magnification\n"
    if not scan_source_for_photometric_correction(planted):
        raise AssertionError("the photometric scanner missed a planted division; it cannot fail")

    # The diagnostic that refutes the models does divide, and it is deliberately
    # not on the value path. Its output reaches no panel: the two range builders
    # take planes and records only.
    for builder in (build_class_range, build_self_range):
        parameters = set(inspect.signature(builder).parameters)
        if parameters & {"diagnostics", "correction", "factor"}:
            raise AssertionError(f"{builder.__name__} accepts a correction argument")
    return [
        f"  {len(checked)} value-path function(s) scanned, none divides by exposure, "
        "magnification, aperture or um/px",
        "  a planted division in synthetic source is found, so the scanner can fail",
        "  neither range builder accepts a correction argument",
    ]


def test_write_path_confinement() -> list[str]:
    """R25. A path resolving outside the output root refuses, including through `..`."""
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary) / "post-processed"
        root.mkdir()
        assert_under_output_root(root / "a" / "b.png", root)
        for candidate in (root / ".." / "raw" / "stolen.png",
                          root.parent / "raw_lif" / "stolen.png",
                          Path("/etc") / "stolen.png"):
            try:
                assert_under_output_root(candidate, root)
            except AssertionError:
                continue
            raise AssertionError(f"a write to {candidate} outside the output root was allowed")
    return [
        "  a path under the output root is allowed",
        "  a `..` escape, a sibling of the root and an absolute path all refuse, after resolve()",
    ]


def test_vocabulary_can_fail() -> list[str]:
    """R16/R17. No role claim, no absolute expression call, in any generated string."""
    clean = {
        "filename": panel_filename(VERDICT_PAIR, "aaaaaaa1", "20260810_noto16c03foxa2_c03_1",
                                   ROLE_FP, 2.411, 2.6711, 1642, 3142),
        "readme_field": "signal above the class pedestal: 1493 counts; the floor is unknown",
    }
    check_vocabulary(clean)
    for label, text in (
        ("role", "this series is the " + "posi" + "tive_con" + "trol arm"),
        ("expression", "12 embryos scored " + "GFP-posi" + "tive"),
        ("comparative", "c03 is " + "brigh" + "ter than random"),
    ):
        try:
            check_vocabulary({label: text})
        except AssertionError:
            continue
        raise AssertionError(f"the vocabulary check accepted a {label} claim")
    return [
        "  a clean filename and a clean README field pass",
        "  a role claim, an absolute expression call and a comparative claim all refuse",
    ]


def test_panel_is_source_dimensions_and_unannotated() -> list[str]:
    """R14/R21. One array per call, written at the source size, verified off the disk."""
    import tempfile
    module_source = Path(__file__).read_text()
    if scan_source_for_annotation(module_source):
        raise AssertionError(
            f"the module calls {scan_source_for_annotation(module_source)}, which would burn "
            "annotation into a panel. A burned-in label cannot be corrected later."
        )
    planted = "ax." + "set_ti" + "tle('embryo 3')\n"
    if not scan_source_for_annotation(planted):
        raise AssertionError("the annotation scanner missed a planted call; it cannot fail")

    rng = np.random.default_rng(3)
    plane = rng.integers(1500, 3000, size=(2048, 2048)).astype(np.uint16)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        path = root / "panel.png"
        written = render_panel(plane, ROLE_FP, {"vmin": 1600.0, "vmax": 2900.0}, path, root)
        on_disk = verify_png_dimensions(path, (2048, 2048))
        try:
            verify_png_dimensions(path, (1024, 1024))
        except AssertionError:
            pass
        else:
            raise AssertionError("the dimension check accepted the wrong expected size")
        if (written["norm"].vmin, written["norm"].vmax) != (1600.0, 2900.0):
            raise AssertionError("the returned Normalize does not carry the requested limits")
    return [
        f"  a 2048x2048 source array writes a {on_disk[0]}x{on_disk[1]} PNG, read back from IHDR",
        "  claiming the wrong expected size refuses, so the check can fail",
        "  the module contains no title, annotate, axis-line, colorbar or text call",
    ]


def test_no_projection_machinery() -> list[str]:
    """R19. No projection routine is reachable, and a stack stops the run."""
    module = sys.modules[__name__]
    for name in ("choose_window", "choose_edf_planes", "extended_depth_of_field",
                 "read_projections", "panel_planes", "profile_planes"):
        if hasattr(module, name):
            raise AssertionError(
                f"{name} is reachable from this module. Leica series here are single planes; a "
                "projection routine in scope is a projection waiting to be applied silently."
            )
    entry = {"series_name": "synthetic", "probe": {"n_z": 1, "n_t": 1, "n_mosaic": 1}}
    assert_single_plane(entry)
    for axis in ("n_z", "n_t", "n_mosaic"):
        stacked = {"series_name": "synthetic", "probe": {"n_z": 1, "n_t": 1, "n_mosaic": 1}}
        stacked["probe"][axis] = 2
        try:
            assert_single_plane(stacked)
        except AssertionError:
            continue
        raise AssertionError(f"a series with {axis} = 2 was accepted as a single plane")
    return [
        "  no projection, focus-window or extended-depth-of-field routine is in scope",
        "  a single plane passes; a z, time or mosaic axis of 2 refuses on each axis",
    ]


def test_bf_and_pair_invariants() -> list[str]:
    """R5/R7/R8. Brightfield never shares, PAIR never comes from one image."""
    def row(dataset: str, role: str, verdict: str, mode: str, n: int, digest: str,
            n_pooled: int | None = None) -> dict[str, Any]:
        return {"dataset_id": dataset, "channel_role": role, "verdict": verdict,
                "contrast_mode": mode, "class_n_members": n, "class_hash": digest,
                "n_pooled": n if n_pooled is None else n_pooled}

    # The brightfield rows sit in a class of two and each renders on its own
    # statistics, which is the honest shape on this file rather than a contrivance.
    honest = [
        row("a", ROLE_FP, VERDICT_PAIR, "shared", 2, "aaaaaaa1"),
        row("b", ROLE_FP, VERDICT_PAIR, "shared", 2, "aaaaaaa1"),
        row("a", ROLE_BF, VERDICT_SOLO, "self", 2, "bbbbbbb1", n_pooled=1),
        row("b", ROLE_BF, VERDICT_SOLO, "self", 2, "bbbbbbb1", n_pooled=1),
    ]
    check_no_bf_shared(honest)
    check_pair_integrity(honest)

    outcomes = []
    for label, plan in (
        ("a brightfield panel with a shared range",
         honest[:2] + [row("a", ROLE_BF, VERDICT_PAIR, "shared", 2, "bbbbbbb1")]),
        ("a class holding both channels",
         [row("a", ROLE_FP, VERDICT_PAIR, "shared", 2, "cccccccc"),
          row("a", ROLE_BF, VERDICT_SOLO, "self", 2, "cccccccc")]),
    ):
        try:
            check_no_bf_shared(plan)
        except AssertionError:
            outcomes.append(label)
            continue
        raise AssertionError(f"check_no_bf_shared accepted {label}")

    for label, plan in (
        ("PAIR on a range built from one image",
         [row("a", ROLE_FP, VERDICT_PAIR, "self", 1, "aaaaaaa1")]),
        ("a shared range under a REFUSED verdict",
         [row("a", ROLE_FP, VERDICT_REFUSED, "shared", 2, "aaaaaaa1")]),
    ):
        try:
            check_pair_integrity(plan)
        except AssertionError:
            outcomes.append(label)
            continue
        raise AssertionError(f"check_pair_integrity accepted {label}")
    return ["  the honest plan passes"] + [f"  refused: {label}" for label in outcomes]


def test_tracker_date_format() -> list[str]:
    """The tracker is queried in its own date format, and a wrong one is visible.

    Pinned because getting it wrong is silent: `lookup_alias` narrows to an empty
    candidate set, returns no construct, and `dataset_id` falls back to the
    series-name token. Every directory name still looks plausible. Two constructs
    in this workbook share the alias `random` and are separated only by date, so
    the scoped lookup is what keeps a panel off the wrong construct.
    """
    if tracker_date("20260810") != "2026-08-10":
        raise AssertionError(f"compact date not converted: {tracker_date('20260810')}")
    if tracker_date("2026-08-10") != "2026-08-10":
        raise AssertionError("an already-hyphenated date was altered")
    if tracker_date(None) is not None:
        raise AssertionError("a missing date did not stay missing")

    table = {"constructs": [{
        "construct_key": "k", "construct_name": "7_NOTO_v2_ISM_NOTO16_C03_foxa2",
        "construct_slug": "noto16c03foxa2", "aliases": {"c03", "foxa2"},
        "blocks": ["2026-08-10"], "dates": ["2026-08-10"],
    }]}
    good = lookup_alias(table, "c03", date=tracker_date("20260810"))
    if good["slug"] != "noto16c03foxa2" or good["tier"] != "alias":
        raise AssertionError(f"the alias tier did not resolve c03: {good}")
    bad = lookup_alias(table, "c03", date="20260810")
    if bad["slug"] is not None:
        raise AssertionError("a compact date unexpectedly matched the tracker")
    return [
        "  20260810 -> 2026-08-10; an already-hyphenated date is untouched",
        f"  c03 resolves to noto16c03foxa2 on the {good['tier']} tier when scoped correctly",
        "  the same lookup scoped with a compact date resolves to nothing, which is the "
        "silent failure this pins",
    ]


def test_field_overlap_separates_a_repeat_from_a_pair() -> list[str]:
    """One specimen photographed twice is flagged; two specimens are not.

    The failure this guards is invisible to every other check in the module: a
    class of two whose members are the same field passes the key equality, the
    gates and the range readback, and still presents one specimen as two. Nothing
    in the metadata separates the two cases, so the frames have to be compared.
    """
    rng = np.random.default_rng(5)
    specimen = rng.integers(1500, 3000, size=(256, 256)).astype(np.uint16)
    repeat = (specimen.astype(np.int32)
              + rng.integers(-20, 20, size=(256, 256))).clip(0, 65535).astype(np.uint16)
    other = rng.integers(1500, 3000, size=(256, 256)).astype(np.uint16)

    same = field_overlap([specimen, repeat], ["a", "a_again"], step=1)
    if not same["any_same_field_suspect"]:
        raise AssertionError(
            f"the same field photographed twice was not flagged: {same['pairs']}"
        )
    distinct = field_overlap([specimen, other], ["a", "b"], step=1)
    if distinct["any_same_field_suspect"]:
        raise AssertionError(
            f"two independent fields were flagged as the same specimen: {distinct['pairs']}"
        )
    return [
        f"  one field plus read noise: ncc {same['pairs'][0]['ncc']:+.3f}, flagged",
        f"  two independent fields: ncc {distinct['pairs'][0]['ncc']:+.3f}, not flagged",
        f"  threshold {SAME_FIELD_SUSPECT_NCC}, untuned, flags rather than gating",
    ]


SELFTESTS = (
    ("the reused fluorescence LUT is monotonic in luminance", test_green_lut_monotonic),
    ("the tracker is queried in its own date format", test_tracker_date_format),
    ("field overlap separates a repeated field from a pair of specimens",
     test_field_overlap_separates_a_repeat_from_a_pair),
    ("the range check reads the Normalize back and can fail", test_range_check_can_fail),
    ("the class key is exact, with no tolerance", test_class_key_is_exact),
    ("no range can span two acquisition classes", test_range_cannot_span_two_classes),
    ("a class of one gets no pooled range", test_singleton_gets_no_class_range),
    ("per-image autoscaling is unreachable", test_autoscale_is_unreachable),
    ("G1 saturation can fire", test_saturation_gate_can_fire),
    ("G2 background agreement can fire", test_background_gate_can_fire),
    ("G3 flat field can fire", test_flat_field_gate_can_fire),
    ("G5 anti-speck can fire", test_anti_speck_gate_can_fire),
    ("G4 refuses a degenerate range instead of widening it",
     test_dynamic_range_gate_never_widens),
    ("G6 and R12 can fire", test_clip_and_container_gates_can_fire),
    ("every gate is wired into the verdict, not merely defined",
     test_every_gate_is_wired_into_the_verdict),
    ("the pooled ceiling is the maximum over the members, and G7 guards it",
     test_pooled_vmax_is_max_of_per_member),
    ("an unknown varying attribute stops the run", test_coverage_gate_can_fail),
    ("the figure-set rule refuses every illegal set", test_figure_set_rule),
    ("the filename is a redundant check on its own digest",
     test_filename_is_a_redundant_check),
    ("every filename field survives a build-and-parse round trip",
     test_panel_filename_round_trip),
    ("two series cannot resolve to one dataset id",
     test_two_series_cannot_share_one_dataset_id),
    ("nothing in the module deletes anything", test_no_deletion_anywhere_in_source),
    ("no photometric correction on the value path", test_no_photometric_correction),
    ("no write escapes the output root", test_write_path_confinement),
    ("no output root lands inside a read-only input tree", test_raw_tree_output_is_refused),
    ("no role claim and no expression call in generated output", test_vocabulary_can_fail),
    ("panels are source-sized and unannotated", test_panel_is_source_dimensions_and_unannotated),
    ("no projection machinery is reachable", test_no_projection_machinery),
    ("brightfield never shares and PAIR never comes from one image",
     test_bf_and_pair_invariants),
)


def run_selftests() -> int:
    results: list[dict[str, str]] = []
    for index, (title, test) in enumerate(SELFTESTS, start=1):
        print("=" * 78)
        print(f"SELF TEST {index}: {title}")
        print("=" * 78)
        lines = test()
        for line in lines:
            print(line)
        print()
        results.append({"name": title, "observed": "passed"})
    print(f"ALL {len(SELFTESTS)} SELF TESTS PASSED")
    return 0


def mutation_test_record() -> list[dict[str, str]]:
    """What each mutation test drove through a gate, for the per-dataset README."""
    return [
        {"name": "R1 range cannot span two classes",
         "mutation": "a 987.7111 ms member inserted into a 171.84 ms class",
         "observed": "build_class_range raised; no panel written"},
        {"name": "R10 the aperture is inside the key",
         "mutation": "one aperture digit changed",
         "observed": "the class digest changed, so the class split"},
        {"name": "G1 saturation",
         "mutation": "a member's saturated fraction set above the limit",
         "observed": "the class was refused"},
        {"name": "G2 background agreement",
         "mutation": "one member's background doubled",
         "observed": "the class was refused"},
        {"name": "G3 flat field",
         "mutation": "500 counts added to one corner of one member",
         "observed": "flat_field_suspect fired and the class was refused"},
        {"name": "G5 anti-speck",
         "mutation": "a 200x200 bright square pasted into one member",
         "observed": "vmax_set_by_one_object fired and the class was refused"},
        {"name": "G4 dynamic range",
         "mutation": "an empty, an inverted and a 20-count range",
         "observed": "all three refused rather than widening"},
        {"name": "G7 clipped ceiling",
         "mutation": "the class ceiling put at the minimum per-member p99.9 instead of the "
                     "maximum",
         "observed": "the class was refused; measured against a 0.15% limit"},
        {"name": "gate wiring into the verdict",
         "mutation": "one class built to trip each wired gate, driven through build_class_range",
         "observed": "every gate returned REFUSED with vmin None and named itself"},
        {"name": "gate wiring, discovered from the namespace",
         "mutation": "G3 deleted from build_class_range AND from GATES_WITH_FIXTURES, the "
                     "two-edit route that left both lists agreeing",
         "observed": "the namespace still holds the gate, so the run refused; before this "
                     "clause the same two edits left 29 of 29 green and republished the class "
                     "G3 refuses as a PAIR"},
        {"name": "the pooled ceiling, at more than two members",
         "mutation": "the maximum per-member p99.9 replaced by the median, and the minimum "
                     "corner background by the last member, on a five-member class",
         "observed": "both refused; at two members the median IS the maximum and the minimum "
                     "sat on the last member, so neither substitution was visible"},
        {"name": "every filename field",
         "mutation": "a role token outside the two channels, an empty dataset_id group, an "
                     "unknown verdict, a short digest and two ragged numbers",
         "observed": "parse_panel_filename refused each; the first two had passed "
                     "check_figure_set as one specimen in two channels"},
        {"name": "two series to one dataset id",
         "mutation": "the series named c03-1 and c03_1, which slugify maps to one id",
         "observed": "build_series_records refused before a pixel was read; the second render "
                     "would have overwritten the first under an identical filename"},
        {"name": "R4 autoscale",
         "mutation": "auto_display_range called with a .lif record",
         "observed": "raised NotImplementedError"},
        {"name": "R24 attribute coverage",
         "mutation": "an unknown attribute made to vary across series",
         "observed": "the run refused and named the attribute"},
        {"name": "R2 figure-set rule",
         "mutation": "the digest token of one filename changed, and one specimen's "
                     "fluorescence put beside another specimen's brightfield",
         "observed": "check_figure_set raised on both"},
        {"name": "R26 range readback",
         "mutation": "one panel given a Normalize with different limits, and one panel "
                     "given a record from another class",
         "observed": "check_shared_ranges raised on both"},
        {"name": "R21 panel dimensions",
         "mutation": "the asserted size given as 1024x1024 for a 2048x2048 panel",
         "observed": "verify_png_dimensions raised"},
        {"name": "R25 write confinement",
         "mutation": "a `..` path, a sibling of the root and an absolute path",
         "observed": "all three refused after resolve()"},
        {"name": "R25 output root inside a read-only input tree",
         "mutation": "an output root one and two components inside a fake raw_lif/, and one "
                     "reached through a symlink",
         "observed": "refuse_raw_tree_output and main() both refused; nothing written"},
        {"name": "R16/R17 vocabulary",
         "mutation": "a role claim, an expression call and a comparative claim",
         "observed": "all three refused"},
    ]


# --------------------------------------------------------------------------
# Construct resolution inputs
# --------------------------------------------------------------------------


def read_curation(path: Path) -> list[dict[str, str]]:
    """Read the curated manifest. Used as a cross-check, never as the slug source."""
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def constructs_from_curation(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Rebuild a `lookup_alias`-shaped construct table from the curated manifest.

    The fallback route, used when the tracker workbook is not reachable. It has no
    alias column, so the alias tier is unavailable and only the exact-slug and
    substring tiers can match. The run records which route resolved each slug, so
    a weaker resolution is visible rather than silent.
    """
    constructs: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row.get("construct_key") or ""
        if not key:
            continue
        entry = constructs.setdefault(key, {
            "construct_key": key,
            "construct_name": row.get("construct_name") or "",
            "construct_slug": row.get("construct_slug") or "",
            "aliases": set(),
            "blocks": [], "dates": [],
        })
        block = row.get("block_id")
        if block and block not in entry["blocks"]:
            entry["blocks"].append(block)
        date = row.get("date")
        if date and date not in entry["dates"]:
            entry["dates"].append(date)
    return {"constructs": [constructs[k] for k in sorted(constructs)],
            "rows": rows, "blocks": [], "warnings": ["rebuilt from curation.csv; "
            "the alias tier is unavailable on this route"]}


def load_construct_table(tracker_path: Path, curation_path: Path) -> dict[str, Any]:
    """Prefer the tracker workbook, fall back to the curated manifest, say which ran."""
    if tracker_path.exists():
        parsed = parse_tracker(tracker_path)
        if parsed.get("constructs"):
            parsed["resolution_route"] = f"parse_tracker({tracker_path.name})"
            return parsed
    curation = read_curation(curation_path)
    parsed = constructs_from_curation(curation)
    parsed["resolution_route"] = f"constructs_from_curation({curation_path.name})"
    return parsed


def curated_gfp_count(rows: list[dict[str, str]], slug: str | None,
                      date: str | None) -> dict[str, Any]:
    """The scored count the tracker recorded for one construct on one date.

    Reported verbatim as a tracker observation. It is a count of specimens the
    operator judged at the microscope, and this module makes no absolute call of
    its own: no fluorescence-negative specimen exists in either exposure group of
    this file, so the autofluorescence floor is unmeasured here.
    """
    for row in rows:
        if row.get("construct_slug") != slug:
            continue
        if date and row.get("date") not in ("", None, date):
            continue
        value = row.get("n_gfp_value") or row.get("n_gfp_raw") or ""
        if value:
            return {"count": value, "date": row.get("date"),
                    "interpretation": row.get("n_gfp_interpretation"),
                    "lossy": row.get("n_gfp_lossy")}
    return {"count": None, "date": date, "interpretation": None, "lossy": None}


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------


def _git_commit() -> str:
    import subprocess
    try:
        result = subprocess.run(
            ["git", "-C", str(_HERE), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=15, check=False)
        return result.stdout.strip() or "unknown"
    except Exception:  # pragma: no cover - provenance only
        return "unknown"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 22), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _constant_attribute(records: list[dict[str, Any]], suffix: str) -> str:
    """One constant attribute value read off the first record, for the README."""
    for record in records:
        for path, value in record["flat_attributes"].items():
            if path.endswith(suffix):
                return value
    return "not recorded"


def measure_all_series(records: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    """Measure every channel of every series once, holding no planes.

    Statistics for the whole file are needed whatever the construct filter is: a
    class range depends on every member of the class, and the batch-level
    diagnostics that justify refusing normalisation depend on all of it. Planes
    are read, measured and released one at a time, so nothing large stays
    resident.
    """
    statistics: dict[tuple[str, str], dict[str, Any]] = {}
    for record in records:
        for role in ROLES:
            plane = read_plane(record, role)
            stats = measure_plane(plane, role)
            stats["dataset_id"] = record["dataset_id"]
            statistics[(record["dataset_id"], role)] = stats
            del plane
    return statistics


def build_batch_diagnostics(records: list[dict[str, Any]],
                            statistics: dict[tuple[str, str], dict[str, Any]],
                            classes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The batch-level measurements every README repeats, computed once."""
    rows = []
    for record in records:
        stats = statistics[(record["dataset_id"], ROLE_FP)]
        rows.append({
            "dataset_id": record["dataset_id"],
            "construct_slug": record["construct_slug"],
            "signal": stats["signal_above_background"],
            "background": stats["corner_background"],
            "magnification": record["magnification"],
            "numerical_aperture": record["numerical_aperture"],
            "exposure_ms": record["exposure_ms"][ROLE_FP],
            "um_px": record["pixel_size_um"],
        })
    white_values = {
        record["dataset_id"]: _constant_attribute([record], "(role=FP)@WhiteValue")
        for record in records
    }
    return {
        "n_series": len(records),
        "rows": rows,
        "photometric": photometric_model_diagnostics(rows),
        "paired_tests": paired_aperture_test(rows),
        "within_construct": within_construct_spread(rows),
        "cross_construct": cross_construct_facts(rows, classes),
        "distinct_fp_white_values": len(set(white_values.values())),
        "n_objective_names": len({r["objective_name"] for r in records}),
        "tl_light_intensity_values": sorted({
            _constant_attribute([r], "(role=BF)@TL_Light-Intensity") for r in records}),
        "fp_global_max": max(statistics[(r["dataset_id"], ROLE_FP)]["max"] for r in records),
        "bf_ceiling_series": {
            r["dataset_id"]: statistics[(r["dataset_id"], ROLE_BF)][
                "pixels_at_container_ceiling"]
            for r in records
            if statistics[(r["dataset_id"], ROLE_BF)]["pixels_at_container_ceiling"] > 0
        },
    }


def _comparability_for(record: dict[str, Any], role: str, verdict: str,
                       class_info: dict[str, Any], records: list[dict[str, Any]],
                       statistics: dict[tuple[str, str], dict[str, Any]],
                       refusal: dict[str, Any] | None) -> dict[str, Any]:
    """The explicit may-and-may-not lists for one panel, each with a measured reason."""
    siblings = [d for d in class_info["members"] if d != record["dataset_id"]]
    may_sit_beside = siblings if verdict == VERDICT_PAIR else []

    by_id = {r["dataset_id"]: r for r in records}
    own_stats = statistics[(record["dataset_id"], ROLE_FP)]
    must_not: list[dict[str, str]] = []
    near_misses: list[dict[str, str]] = []
    for other in records:
        if other["dataset_id"] == record["dataset_id"]:
            continue
        if other["dataset_id"] in may_sit_beside:
            continue
        other_stats = statistics[(other["dataset_id"], ROLE_FP)]
        reasons = []
        if other["construct_slug"] != record["construct_slug"]:
            reasons.append(f"a different construct ({other['construct_slug']})")
        if other["exposure_ms"][ROLE_FP] != record["exposure_ms"][ROLE_FP]:
            ratio = (max(other["exposure_ms"][ROLE_FP], record["exposure_ms"][ROLE_FP])
                     / min(other["exposure_ms"][ROLE_FP], record["exposure_ms"][ROLE_FP]))
            reasons.append(
                f"fluorescence exposure {other['exposure_ms'][ROLE_FP]:.4f} ms against "
                f"{record['exposure_ms'][ROLE_FP]:.4f} ms, a ratio of {ratio:.3f}x"
            )
        if other["magnification"] != record["magnification"]:
            reasons.append(
                f"magnification {other['magnification']} against {record['magnification']}"
            )
        if other["numerical_aperture"] != record["numerical_aperture"]:
            reasons.append(
                f"recorded aperture {other['numerical_aperture']} against "
                f"{record['numerical_aperture']}"
            )
        if own_stats["signal_above_background"] > 0 and other_stats["signal_above_background"] > 0:
            step = (max(own_stats["signal_above_background"],
                        other_stats["signal_above_background"])
                    / min(own_stats["signal_above_background"],
                          other_stats["signal_above_background"]))
            reasons.append(f"measured signal {step:.2f}x apart with no established cause")
        must_not.append({"dataset_id": other["dataset_id"], "reason": "; ".join(reasons)})

        # A near miss is a pair the key separates on a small margin. Naming them is
        # what stops somebody reading two close numbers as "close enough": the
        # margin in um/px can be a fraction of a percent while the recorded
        # aperture differs by a factor.
        if (other["construct_slug"] != record["construct_slug"]
                and record["pixel_size_um"] and other["pixel_size_um"]):
            margin = abs(other["pixel_size_um"] - record["pixel_size_um"])
            relative = margin / record["pixel_size_um"]
            if 0 < relative < 0.005:
                aperture_ratio = None
                if record["numerical_aperture"] and other["numerical_aperture"]:
                    aperture_ratio = ((other["numerical_aperture"] ** 2)
                                      / (record["numerical_aperture"] ** 2))
                near_misses.append({
                    "dataset_id": other["dataset_id"],
                    "reason": (
                        f"um/px {other['pixel_size_um']:.4f} sits {relative:.3%} from "
                        f"{record['pixel_size_um']:.4f}, a different construct, and the "
                        f"recorded aperture squared differs by "
                        f"{aperture_ratio:.2f}x" if aperture_ratio else
                        f"um/px {other['pixel_size_um']:.4f} sits {relative:.3%} away"
                    ),
                })
    return {"may_sit_beside": may_sit_beside,
            "must_not_be_compared_with": must_not,
            "near_misses": near_misses,
            "refusal": refusal}


def render_batch(  # noqa: C901 - one block per pipeline stage
    lif_path: Path, out_root: Path, curation_path: Path, tracker_path: Path,
    construct_filter: str | None, args: argparse.Namespace,
) -> int:
    """Plan the whole batch, then render only what the filter selects.

    The partition runs over every series in the file before any pixel is read,
    because a class range depends on every member of its class and the filter must
    not be able to change one. Filtering decides what gets written, never what a
    range is built from.
    """
    started = time.time()
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    commit = _git_commit()

    print("=" * 78)
    print("STAGE 0  read the file and derive the acquisition-class key")
    print("=" * 78)
    read = read_lif_series(lif_path)
    print(f"  {read['n_series']} series in {lif_path.name}")

    parsed_tracker = load_construct_table(tracker_path, curation_path)
    curation_rows = read_curation(curation_path)
    print(f"  construct table: {parsed_tracker['resolution_route']}, "
          f"{len(parsed_tracker.get('constructs', []))} construct(s)")

    # Reused from `_ingest` so the date this run reads is the date the rest of the
    # pipeline reads from the same path.
    date = _ingest._date_from_parts(lif_path.parts)
    print(f"  path date {date} -> tracker date {tracker_date(date)}")
    records = build_series_records(read, parsed_tracker, lif_path, date)
    unresolved = [r["series_name"] for r in records if r["construct"]["slug"] is None]
    if unresolved:
        print(f"  WARNING {len(unresolved)} series did not resolve to a tracker construct: "
              f"{unresolved}. Their slugs are provisional series-name tokens.")
    tiers = sorted({r["construct"]["tier"] for r in records})
    print(f"  construct slugs resolved on tracker tier(s): {tiers}")

    diff = diff_attributes([r["flat_attributes"] for r in records])
    for line in check_attribute_coverage(diff):
        print(line)
    print()

    print("=" * 78)
    print("STAGE 1  partition into acquisition classes, before any pixel is read")
    print("=" * 78)
    classes = partition_classes(records)
    for digest in sorted(classes, key=lambda d: (classes[d]["channel_role"], d)):
        info = classes[digest]
        print(f"  {digest} {info['channel_role']:<2} n={info['n_members']:<2} "
              f"construct(s)={','.join(info['construct_slugs']) or 'unresolved'}  "
              f"{', '.join(info['members'])}")
    fp_classes = {d: i for d, i in classes.items() if i["channel_role"] == ROLE_FP}
    print(f"\n  {len(fp_classes)} fluorescence class(es): "
          f"{sum(1 for i in fp_classes.values() if i['n_members'] >= 2)} with two or more "
          f"members, {sum(1 for i in fp_classes.values() if i['n_members'] == 1)} singleton(s)")
    spanning = [d for d, i in fp_classes.items() if len(i["construct_slugs"]) > 1]
    print(f"  {len(spanning)} fluorescence class(es) span more than one construct")
    print()

    print("=" * 78)
    print("STAGE 2  measure every channel of every series")
    print("=" * 78)
    statistics = measure_all_series(records)
    print(f"  {len(statistics)} (series, channel) measurement(s)")
    batch = build_batch_diagnostics(records, statistics, classes)
    print(f"  fluorescence global max {batch['fp_global_max']:.0f} counts, "
          f"{batch['fp_global_max'] / CONTAINER_CEILING:.2%} of the container")
    print(f"  distinct fluorescence WhiteValue across the batch: "
          f"{batch['distinct_fp_white_values']} of {batch['n_series']}")
    print(f"  transmitted-light intensity values: {batch['tl_light_intensity_values']}")
    print()

    print("=" * 78)
    print("STAGE 3  build one display range per class")
    print("=" * 78)
    selected = [r for r in records
                if construct_filter is None or r["construct_slug"] == construct_filter]
    if not selected:
        print(f"  no series matched --construct {construct_filter!r}. Available: "
              f"{sorted({r['construct_slug'] for r in records})}")
        return 2
    selected_ids = {r["dataset_id"] for r in selected}
    print(f"  {len(selected)} series selected"
          + (f" by --construct {construct_filter}" if construct_filter else ""))

    by_id = {r["dataset_id"]: r for r in records}
    class_ranges: dict[str, dict[str, Any]] = {}
    for digest, info in sorted(classes.items()):
        if not (set(info["members"]) & selected_ids):
            continue
        role = info["channel_role"]
        if role == ROLE_BF:
            continue  # brightfield never pools; every panel is SOLO on its own limits
        members = [{
            "dataset_id": member,
            "class_key": by_id[member]["class_key"][role],
            "class_hash": by_id[member]["class_hash"][role],
            "stats": statistics[(member, role)],
        } for member in info["members"]]
        planes = [read_plane(by_id[member], role) for member in info["members"]]
        result = build_class_range(members, planes, role)
        del planes
        if result is None:
            print(f"  {digest} {role} n=1  SOLO, no pooled range")
            continue
        class_ranges[digest] = result
        for pair in result.get("field_overlap", {}).get("pairs", []):
            flag = "SAME FIELD SUSPECT" if pair["same_field_suspect"] else "distinct fields"
            print(f"    field overlap {pair['left']} vs {pair['right']}: "
                  f"ncc {pair['ncc']:+.3f}  {flag}")
        if result["verdict"] == VERDICT_PAIR:
            print(f"  {digest} {role} n={result['n_members']}  PAIR  "
                  f"vmin {result['vmin']:.0f} vmax {result['vmax']:.0f}")
        else:
            refusal = result["refusal"]
            print(f"  {digest} {role} n={result['n_members']}  REFUSED by "
                  f"{refusal['gate']} (measured {_fmt(refusal['measured'], 4)} against "
                  f"threshold {_fmt(refusal['threshold'], 4)})")
    print()

    print("=" * 78)
    print("STAGE 4  render")
    print("=" * 78)
    plan: list[dict[str, Any]] = []
    written: list[Path] = []
    withheld: list[dict[str, str]] = []
    per_dataset: dict[str, dict[str, Any]] = defaultdict(dict)

    for record in selected:
        for role in ROLES:
            digest = record["class_hash"][role]
            info = classes[digest]
            stats = statistics[(record["dataset_id"], role)]
            class_range = class_ranges.get(digest)

            if role == ROLE_BF:
                verdict, contrast_mode = VERDICT_SOLO, "self"
                display = build_self_range({"dataset_id": record["dataset_id"],
                                            "stats": stats},
                                           read_plane(record, role), role)
            elif class_range is not None and class_range["verdict"] == VERDICT_PAIR:
                verdict, contrast_mode = VERDICT_PAIR, "shared"
                display = dict(class_range)
            elif class_range is not None:
                verdict, contrast_mode = VERDICT_REFUSED, "self"
                display = build_self_range({"dataset_id": record["dataset_id"],
                                            "stats": stats},
                                           read_plane(record, role), role)
                display["refusal"] = display["refusal"] or class_range["refusal"]
            else:
                verdict, contrast_mode = VERDICT_SOLO, "self"
                display = build_self_range({"dataset_id": record["dataset_id"],
                                            "stats": stats},
                                           read_plane(record, role), role)

            own_refusal = display.get("refusal") if contrast_mode == "self" else None
            if own_refusal is not None and own_refusal.get("gate", "").startswith(
                    ("G4", "G6", "R12")):
                # The panel's own range is unusable, so no panel is written at all.
                withheld.append({
                    "dataset_id": record["dataset_id"], "channel_role": role,
                    "reason": own_refusal["reason"], "gate": own_refusal["gate"],
                })
                per_dataset[record["dataset_id"]].setdefault("withheld", {})[role] = (
                    f"withheld by {own_refusal['gate']}: {own_refusal['reason']}"
                )
                print(f"  WITHHELD {record['dataset_id']} {role}: {own_refusal['gate']}")
                continue

            filename = panel_filename(
                verdict, digest, record["dataset_id"], role,
                float(record["magnification"]), float(record["pixel_size_um"]),
                display["vmin"], display["vmax"])
            directory = out_root / record["dataset_id"]
            path = directory / filename
            plane = read_plane(record, role)
            result = render_panel(plane, role, display, path, out_root)
            on_disk = verify_png_dimensions(path, (plane.shape[1], plane.shape[0]))
            clipped = clipped_fractions(plane, display["vmin"], display["vmax"])
            speck = largest_component_share(plane, display["vmax"])
            del plane
            written.append(path)

            row = {
                "dataset_id": record["dataset_id"], "channel_role": role,
                "verdict": verdict, "contrast_mode": contrast_mode,
                "class_hash": digest, "class_n_members": info["n_members"],
                "n_pooled": display.get("n_members", 1) if contrast_mode == "shared" else 1,
                "norm": result["norm"], "filename": filename, "path": path,
                "flat_attributes": record["flat_attributes"],
                "source_lif": record["source_lif"],
                "vmin": int(round(display["vmin"])), "vmax": int(round(display["vmax"])),
                "width": on_disk[0], "height": on_disk[1],
                "clipped_low_fraction": clipped["clipped_low_fraction"],
                "clipped_high_fraction": clipped["clipped_high_fraction"],
                "saturated_fraction": stats["saturated_fraction"],
                "display": display, "record": record, "stats": stats,
                "anti_speck": speck,
            }
            plan.append(row)
            stats["anti_speck"] = speck
            per_dataset[record["dataset_id"]][role] = row
            print(f"  {filename}  {on_disk[0]}x{on_disk[1]}")
    print()

    print("=" * 78)
    print("STAGE 5  verify what the panels actually received")
    print("=" * 78)
    for line in check_shared_ranges(plan, class_ranges):
        print(line)
    for line in check_no_bf_shared(plan):
        print(line)
    for line in check_pair_integrity(plan):
        print(line)

    generated = {row["filename"]: row["filename"] for row in plan}
    for line in check_vocabulary(generated):
        print(line)
    print()

    print("=" * 78)
    print("STAGE 6  per-dataset README and metadata")
    print("=" * 78)
    source_bytes = lif_path.stat().st_size
    source_hash = _sha256(lif_path)
    for dataset in sorted(per_dataset):
        record = by_id[dataset]
        dataset_dir = out_root / dataset
        payload = assemble_dataset(
            record, per_dataset[dataset], classes, class_ranges, records, statistics,
            batch, curation_rows, lif_path, out_root, source_bytes, source_hash,
            timestamp, commit, read, args)
        readme = render_readme(payload)
        check_vocabulary({f"{dataset}/README.md": readme})
        readme_path = assert_under_output_root(dataset_dir / "README.md", out_root)
        readme_path.parent.mkdir(parents=True, exist_ok=True)
        readme_path.write_text(readme)
        metadata_path = assert_under_output_root(
            dataset_dir / "panel_metadata.json", out_root)
        metadata_path.write_text(json.dumps(build_panel_metadata(payload), indent=1,
                                            default=str))
        print(f"  {dataset}/README.md and panel_metadata.json")
    print()

    print("=" * 78)
    print("STAGE 7  the comparability index")
    print("=" * 78)
    index_rows = build_index_rows(classes, class_ranges, by_id, statistics, selected_ids)
    index_path = write_comparability_index(index_rows, out_root)
    markdown_path = write_comparability_markdown(index_rows, batch, out_root, timestamp)
    check_vocabulary({str(index_path): index_path.read_text(),
                      str(markdown_path): markdown_path.read_text()})
    print(f"  {index_path}  {len(index_rows)} class row(s)")
    print(f"  {markdown_path}")

    existing = sorted(p for p in out_root.rglob("*.png"))
    orphans = [p for p in existing if p not in set(written)]
    if orphans:
        print(f"\n  {len(orphans)} panel(s) on disk with no row in this run. Named, never "
              "removed -- this filesystem has no snapshots and no trash:")
        for orphan in orphans:
            print(f"    STALE {orphan}")
    if withheld:
        print(f"\n  {len(withheld)} panel(s) withheld by a gate:")
        for item in withheld:
            print(f"    {item['dataset_id']} {item['channel_role']}: {item['gate']}")

    print(f"\nwrote {len(written)} panel(s) under {out_root}")
    print(f"deleted 0 files. Nothing outside {out_root} was written.")
    print(f"elapsed {time.time() - started:.1f} s")
    print_open_questions(batch, classes, class_ranges)
    return 0


def assemble_dataset(  # noqa: C901 - one block per README section
    record: dict[str, Any], panels_by_role: dict[str, Any],
    classes: dict[str, dict[str, Any]], class_ranges: dict[str, dict[str, Any]],
    records: list[dict[str, Any]], statistics: dict[tuple[str, str], dict[str, Any]],
    batch: dict[str, Any], curation_rows: list[dict[str, str]],
    lif_path: Path, out_root: Path, source_bytes: int, source_hash: str,
    timestamp: str, commit: str, read: dict[str, Any], args: argparse.Namespace,
) -> dict[str, Any]:
    """Gather everything one dataset directory needs to state and to caveat."""
    dataset = record["dataset_id"]
    construct = record["construct"]
    um_px = float(record["pixel_size_um"])
    panels = [row for role, row in panels_by_role.items()
              if role in ROLES and isinstance(row, dict) and "filename" in row]
    withheld = panels_by_role.get("withheld", {})

    magnification_name = record["magnification_from_name"]
    if magnification_name is None:
        agreement = "the series name states no magnification, so there is nothing to cross-check"
    else:
        difference = abs(magnification_name - record["magnification"]) / record["magnification"]
        agreement = (
            f"they agree to {difference:.1%}" if difference < 0.02
            else f"they DISAGREE by {difference:.1%}; the metadata decides"
        )

    display: dict[str, Any] = {}
    comparability: dict[str, Any] = {}
    stats_out: dict[str, Any] = {}
    for role in ROLES:
        row = panels_by_role.get(role)
        if not isinstance(row, dict) or "filename" not in row:
            continue
        digest = record["class_hash"][role]
        class_range = class_ranges.get(digest)
        entry = dict(row["display"])
        entry.update({
            "verdict": row["verdict"],
            "clipped_low_fraction": row["clipped_low_fraction"],
            "clipped_high_fraction": row["clipped_high_fraction"],
            "range_readback_check": "passed",
            "autoscale_available": False,
            "ignored_leica_fields": {
                field: _constant_attribute([record], f"(role={role})@{field}")
                for field in ("WhiteValue", "BlackValue", "BackgroundLUT")
            },
            "distinct_white_values_in_batch": batch["distinct_fp_white_values"],
            "n_series_in_file": batch["n_series"],
        })
        entry["ignored_leica_fields"]["AutoContrastGamma"] = _constant_attribute(
            [record], "@AutoContrastGamma")
        entry["ignored_leica_fields"]["camera Gamma"] = _constant_attribute([record], "@Gamma")
        entry.pop("refusal", None)
        display[role] = entry
        stats_out[role] = statistics[(dataset, role)]
        comparability[role] = _comparability_for(
            record, role, row["verdict"], classes[digest], records, statistics,
            class_range["refusal"] if class_range else None)

    spread = batch["within_construct"].get(record["construct_slug"] or "unresolved", {})
    cross = batch["cross_construct"]
    gfp = curated_gfp_count(curation_rows, record["construct_slug"], record["date"])
    fp_stats = statistics[(dataset, ROLE_FP)]

    caption_fields = [
        f"magnification {_fmt(record['magnification'])}x [F]",
        f"um/px {_fmt(um_px, 6)} [F]",
        f"objective `{record['objective_name']}` at zoom {_fmt(record['mic_zoom'])} [F]",
        f"recorded aperture {_fmt(record['numerical_aperture'], 6)} [F], and [U] on its meaning",
        f"fluorescence exposure {_fmt(record['exposure_ms'][ROLE_FP])} ms through a "
        f"`{record['fluo_cube'][ROLE_FP]}` cube at {_fmt(record['emission_nm'][ROLE_FP])} nm "
        "emission [F]",
        f"transmitted-light exposure {_fmt(record['exposure_ms'][ROLE_BF])} ms at intensity "
        f"{_constant_attribute([record], '(role=BF)@TL_Light-Intensity')} [F]",
        f"reporter {REPORTER_FLUOROPHORE} [T]",
        "single optical plane, no projection [F]",
    ]
    if ROLE_FP in display:
        caption_fields.append(
            f"fluorescence display range {display[ROLE_FP]['vmin']:.0f}-"
            f"{display[ROLE_FP]['vmax']:.0f} counts, "
            f"{display[ROLE_FP]['vmax_rule']} [M]")
    if gfp["count"]:
        caption_fields.append(
            f"{gfp['count']} embryos scored by the operator for this construct on "
            f"{gfp['date']} [T]")

    sentence = (
        f"{record['construct_slug']} ({construct['construct_name']}), single optical plane, "
        f"{_fmt(record['magnification'])}x, {_fmt(um_px, 4)} um/px, {REPORTER_FLUOROPHORE} "
        f"through a {record['fluo_cube'][ROLE_FP]} filter cube at "
        f"{_fmt(record['emission_nm'][ROLE_FP])} nm emission, "
        f"{_fmt(record['exposure_ms'][ROLE_FP])} ms exposure"
    )
    if ROLE_FP in display:
        sentence += (
            f", linear display range {display[ROLE_FP]['vmin']:.0f}-"
            f"{display[ROLE_FP]['vmax']:.0f} raw counts")
    sentence += "."

    refusals = [
        {
            "name": "no cross-construct comparison from this file",
            "statement": (
                "No panel set drawn from this `.lif` supports a claim that one construct's "
                "signal exceeds another's, in either channel, at any magnification. The figure "
                "batch was shot for is not assemblable from it."
            ),
            "evidence": [
                f"{cross['n_fp_classes_spanning_two_constructs']} of "
                f"{cross['n_fp_classes']} fluorescence acquisition classes span more than one "
                "construct [M]",
                f"fluorescence exposure maps to constructs as "
                f"{cross['exposure_ms_to_constructs']}; perfectly confounded: "
                f"{cross['exposure_perfectly_confounded_with_construct']} [F]",
                f"this construct's own spread across its own series is "
                f"{_fmt(spread.get('spread'))}x [M], so an ordering between constructs is not "
                "resolvable even before the exposure confound is counted",
            ],
        },
        {
            "name": "no absolute call about the reporter",
            "statement": (
                "This dataset reports counts above the class pedestal and states that the floor "
                "is unknown. It makes no absolute statement about whether the reporter is "
                "detectable in this specimen."
            ),
            "evidence": [
                f"signal above background here is "
                f"{fp_stats['signal_above_background']:.0f} counts on a pedestal of "
                f"{fp_stats['corner_background']:.0f} counts [M]",
                "no specimen without the reporter exists in either exposure group of this file, "
                f"so the yolk autofluorescence floor under {REPORTER_FLUOROPHORE} through a "
                f"{record['fluo_cube'][ROLE_FP]} cube at "
                f"{_fmt(record['emission_nm'][ROLE_FP])} nm is unmeasured [M]",
            ],
        },
    ]

    provenance_table = [
        ("dataset_id", dataset, "[I]"),
        ("construct name", construct["construct_name"] or "unresolved", "[T]"),
        ("construct slug", record["construct_slug"], "[T]"),
        ("construct role", "unconfirmed", "[U]"),
        ("magnification", _fmt(record["magnification"]), "[F]"),
        ("magnification from the series name", _fmt(magnification_name), "[I]"),
        ("um/px", _fmt(um_px, 6), "[F]"),
        ("numerical aperture", _fmt(record["numerical_aperture"], 6), "[F] value, [U] meaning"),
        ("fluorescence exposure ms", _fmt(record["exposure_ms"][ROLE_FP]), "[F]"),
        ("single optical plane", "true", "[M]"),
        ("corner background, fluorescence", f"{fp_stats['corner_background']:.1f}", "[M]"),
        ("p99.9, fluorescence", f"{fp_stats['p99_9']:.1f}", "[M]"),
        ("signal above background", f"{fp_stats['signal_above_background']:.1f}", "[M]"),
        ("class digest, fluorescence", record["class_hash"][ROLE_FP], "[I]"),
        ("scored count from the tracker", str(gfp["count"]), "[T]"),
        ("human reviewed", "false", "[M]"),
    ]

    command = (
        f"module load anaconda\n"
        f"export PYTHONPATH=/hpc/scratch/group.data.science/yang-joon.kim/"
        f"agenticCRE-validation-pylibs:$PYTHONPATH\n"
        f"conda run -n viscy python {Path(__file__).name} \\\n"
        f"    --lif {lif_path} \\\n"
        f"    --out-root {out_root} \\\n"
        f"    --curation {args.curation}"
        + (f" \\\n    --construct {args.construct}" if args.construct else "")
    )

    return {
        "generated_utc": timestamp,
        "by_role": {role: {
            "verdict": row["verdict"], "class8": row["class_hash"],
            "class_n_members": row["class_n_members"],
        } for role, row in panels_by_role.items()
            if role in ROLES and isinstance(row, dict) and "filename" in row},
        "withheld": withheld,
        "identity": {
            "dataset_id": dataset,
            "construct_name": construct["construct_name"] or "unresolved",
            "construct_slug": record["construct_slug"],
            "construct_tier": construct["tier"],
            "construct_hint": construct["hint"],
            "source_lif_path": str(lif_path),
            "source_bytes": source_bytes,
            "source_sha256": source_hash,
            "series_index": record["series_index"],
            "series_name": record["series_name"],
            "date": record["date"],
            "reader": read["probe"]["reader"],
            "reader_version": read["probe"].get("reader_version"),
            "git_commit": commit,
        },
        "geometry": {
            "shape": record["shape"], "dtype": record["dtype"],
            "n_z": record["n_z"], "n_t": record["n_t"], "n_mosaic": record["n_mosaic"],
            "role_source": "IL_Shutter / TL_Shutter, cross-checked against the channel names",
            "projection": "none",
            "channel_index": record["channel_index"],
        },
        "optics": {
            "magnification": record["magnification"],
            "magnification_from_name": magnification_name,
            "name_agreement_verdict": agreement,
            "pixel_size_um": um_px, "pixel_size_um_y": record["pixel_size_um_y"],
            "numerical_aperture": record["numerical_aperture"],
            "objective_name": record["objective_name"],
            "objective_number": _constant_attribute([record], "@ObjectiveNumber"),
            "mic_zoom": record["mic_zoom"],
            "microscope_model": _constant_attribute([record], "@MicroscopeModel"),
            "software": _constant_attribute([record], "@Software"),
            "sensor_pixel_size_um": _constant_attribute([record], "@TheoCamSensorPixelSizeX"),
            "n_series_in_file": batch["n_series"],
            "n_objective_names": batch["n_objective_names"],
        },
        "acquisition": {
            "class_key": {role: record["class_key"][role] for role in display},
            "class_hash": {role: record["class_hash"][role] for role in display},
            "class_n_members": {role: classes[record["class_hash"][role]]["n_members"]
                                for role in display},
            "class_members": {role: classes[record["class_hash"][role]]["members"]
                              for role in display},
            "derivation": (
                "Every attribute of every Image subtree was flattened and diffed across all "
                f"{batch['n_series']} series. {len(diff_attributes([r['flat_attributes'] for r in records])['varying'])} "
                "attributes vary. Each one sits either on the class key or on an affirmative, "
                "itemised allowlist of attributes certified not to change a pixel value. An "
                "attribute that varies and sits on neither stops the run and is named. The list "
                "is affirmative rather than a substring blocklist, because a blocklist keyed on the "
                "token \"position\" swallows StereoTLBase_Position, which is a real "
                "transmitted-light setting that varies here"
            ),
            "per_role": {role: {
                "exposure_ms": record["exposure_ms"][role],
                "fluo_cube": record["fluo_cube"][role],
                "emission_nm": record["emission_nm"][role],
                "bit_depth": 16,
            } for role in ROLES},
            "tl_light_intensity": _constant_attribute([record], "(role=BF)@TL_Light-Intensity"),
            "tl_block_role": ROLE_BF,
            "tl_light_intensity_values": batch["tl_light_intensity_values"],
            "camera_settings": {
                name: _constant_attribute([record], f"@{name}") for name in (
                    "GainValue", "GainStringValue", "EMGainValue", "OffsetValue",
                    "BinningValuePrecise", "IrisValue", "ShutterMode",
                    "StereoTLBase_Aperture", "StereoTLBase_Position", "StereoTLContrastMode",
                )
            },
            "not_recorded_evidence": {
                name: _constant_attribute([record], f"@{name}") for name in (
                    "Intensity", "IntensityMode", "FieldDiaphragmValue",
                    "ApertureDiaphragmValue", "OnlineShadingCorrection",
                    "OnlineShadingCorrectionActivationState",
                )
            },
        },
        "display": display,
        "statistics": stats_out,
        "comparability": comparability,
        "panels": [{
            "filename": row["filename"], "channel_role": row["channel_role"],
            "verdict": row["verdict"], "vmin": row["vmin"], "vmax": row["vmax"],
            "clipped_low_fraction": row["clipped_low_fraction"],
            "clipped_high_fraction": row["clipped_high_fraction"],
            "width": row["width"], "height": row["height"],
            "saturated_fraction": row["saturated_fraction"],
        } for row in panels],
        "provenance_table": provenance_table,
        "caption_kit": {"fields": caption_fields, "sentence": sentence},
        "scale_bar": {"um_px": um_px, "frame_px": int(record["shape"][-1]),
                      "frame_um": int(record["shape"][-1]) * um_px,
                      "frame_mm": int(record["shape"][-1]) * um_px / 1000.0,
                      **_scale_bar_pixels(um_px)},
        "within_construct_spread": {
            "construct_slug": record["construct_slug"], **spread,
            "interpretation": (
                f"This construct's own spread across its own series is "
                f"{_fmt(spread.get('spread'))}x. No magnitude claim below that figure is "
                "resolvable from this file, and the exposure confound is a separate and "
                "independent reason no claim across constructs is available at all."
            ),
        },
        "refusals": refusals,
        "normalisation": {
            "diagnostics": batch["photometric"],
            "paired_tests": batch["paired_tests"],
        },
        "not_established": [
            "which arm of the experiment this construct is [U]",
            "whether the recorded NumericalAperture is a system aperture or a "
            "zoom-dependent software figure [U]. One physical lens carries "
            f"{batch['n_objective_names']} objective names across this file",
            "the optical transfer factor. The file holds no calibration series -- no dye slide, "
            "no uniform field, no one field imaged at two zoom settings -- so it is "
            "unidentifiable even in principle",
            "whether the two exposure groups can be related at all",
            "the exported RGB TIFFs beside this file are excluded: 8-bit photometric RGB, three "
            "samples per pixel, the lookup table baked in and the 16-bit range gone, so "
            "measurement_safe is false. They are provenance only and nothing is rendered from "
            "them",
        ],
        "reproduce": {
            "commands": command.splitlines(),
            "git_commit": commit,
            "input": str(lif_path),
            "output_root": str(out_root),
            "timestamp": timestamp,
            "matplotlib_backend": matplotlib.get_backend(),
            "write_assertion": (
                f"every write resolved under {out_root} before the file was opened"),
            "delete_assertion": (
                "no file was deleted. This module contains no deletion call and a self-test "
                "asserts it"),
        },
        "mutation_tests": mutation_test_record(),
    }


def build_index_rows(classes: dict[str, dict[str, Any]],
                     class_ranges: dict[str, dict[str, Any]],
                     by_id: dict[str, dict[str, Any]],
                     statistics: dict[tuple[str, str], dict[str, Any]],
                     selected_ids: set[str]) -> list[dict[str, Any]]:
    """One row per acquisition class touched by this run."""
    rows = []
    for digest in sorted(classes, key=lambda d: (classes[d]["channel_role"], d)):
        info = classes[digest]
        if not (set(info["members"]) & selected_ids):
            continue
        role = info["channel_role"]
        class_range = class_ranges.get(digest)
        if role == ROLE_BF:
            verdict = VERDICT_SOLO
        elif class_range is None:
            verdict = VERDICT_SOLO
        else:
            verdict = class_range["verdict"]
        refusal = (class_range or {}).get("refusal") or {}
        first = by_id[info["members"][0]]
        rows.append({
            "class_digest": digest,
            "channel_role": role,
            "verdict": verdict,
            "n_members": info["n_members"],
            "members": ";".join(info["members"]),
            "construct_slugs": ";".join(info["construct_slugs"]),
            "vmin_counts": "" if not class_range or class_range["vmin"] is None
                           else int(round(class_range["vmin"])),
            "vmax_counts": "" if not class_range or class_range["vmax"] is None
                           else int(round(class_range["vmax"])),
            "magnification": first["magnification"],
            "um_px": first["pixel_size_um"],
            "exposure_ms": first["exposure_ms"][role],
            "numerical_aperture": first["numerical_aperture"],
            "objective_name": first["objective_name"],
            "refusal_gate": refusal.get("gate", ""),
            "refusal_measured": refusal.get("measured", ""),
            "refusal_threshold": refusal.get("threshold", ""),
            "refusal_reason": refusal.get("reason", ""),
            "field_overlap_ncc": ";".join(
                f"{q['left']}|{q['right']}|{q['ncc']:+.3f}"
                for q in (class_range or {}).get("field_overlap", {}).get("pairs", [])),
            "same_field_suspect": (class_range or {}).get(
                "field_overlap", {}).get("any_same_field_suspect", ""),
            "may_sit_beside": ";".join(info["members"]) if verdict == VERDICT_PAIR else "none",
        })
    return rows


def write_comparability_markdown(rows: list[dict[str, Any]], batch: dict[str, Any],
                                 out_root: Path, timestamp: str) -> Path:
    """The human-readable companion to the index. Same facts, no new ones."""
    cross = batch["cross_construct"]
    out = [
        "# What may sit beside what",
        "",
        f"Generated {timestamp}. `COMPARABILITY.csv` beside this file is authoritative.",
        "",
        "## The rule",
        "",
        "Group a candidate figure set by channel. For every channel present, that channel's",
        "subset of filenames must be byte-identical outside the `dataset_id` group. A set",
        "spanning more than one channel must also carry a single `dataset_id`, so one",
        "specimen's two channels may sit together -- that is one specimen in two channels,",
        "not a comparison -- while one specimen's fluorescence beside another specimen's",
        "brightfield is refused.",
        "",
        "`check_figure_set(filenames)` in `07_render_lif.py` implements exactly that and",
        "raises on any illegal set. This pipeline emits no montage, contact sheet,",
        "side-by-side, tiled overview or combined image of any kind. Figure assembly is a",
        "human step, run through the checker.",
        "",
        "## What this file permits",
        "",
        f"- {cross['n_fp_classes']} fluorescence acquisition class(es) over "
        f"{batch['n_series']} series",
        f"- {cross['n_fp_classes_spanning_two_constructs']} of them span more than one construct",
        f"- fluorescence exposure maps to constructs as `{cross['exposure_ms_to_constructs']}`",
        f"- exposure perfectly confounded with construct: "
        f"`{cross['exposure_perfectly_confounded_with_construct']}`",
        "",
        "**No cross-construct brightness comparison -- no ratio, no multiple, no ranking, no",
        "claim that one construct's signal exceeds another's -- is available from this file, in",
        "either channel, at any magnification.** The figure this batch was shot for is not",
        "assemblable from it. Locking fluorescence exposure across every arm in one session",
        "moves that comparison from refused to available in one step.",
        "",
        "## Within-construct spread",
        "",
        "| construct | series | signals above background (counts) | spread | exposures (ms) |",
        "|---|---|---|---|---|",
    ]
    for slug, info in sorted(batch["within_construct"].items()):
        out.append(f"| `{slug}` | {info['n_series']} | {info['signals_above_background']} | "
                   f"{_fmt(info['spread'])}x | {info['exposures_ms']} |")
    out += [
        "",
        "No column above ranks or orders one construct against another, and none may be read",
        "that way: each construct sits at its own exposure and its own magnification.",
        "",
        "## Classes",
        "",
        "| digest | channel | verdict | n | members | vmin | vmax | mag | um/px | "
        "exposure ms | refused by |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        out.append(
            f"| `{row['class_digest']}` | {row['channel_role']} | {row['verdict']} | "
            f"{row['n_members']} | {row['members'].replace(';', '<br>')} | "
            f"{row['vmin_counts']} | {row['vmax_counts']} | {row['magnification']} | "
            f"{_fmt(row['um_px'], 4)} | {_fmt(row['exposure_ms'])} | "
            f"{row['refusal_gate'] or '-'} |"
        )
    out += [
        "",
        "## Brightfield",
        "",
        "Every brightfield panel is `SOLO` on its own statistics and never carries `PAIR`.",
        f"Brightfield reaches the container ceiling in {len(batch['bf_ceiling_series'])} "
        "series of this file",
    ]
    if batch["bf_ceiling_series"]:
        for dataset, count in sorted(batch["bf_ceiling_series"].items()):
            out.append(f"- `{dataset}`: {count} pixel(s) at the ceiling")
    out += [
        "",
        "so the brightfield ceiling is unknown wherever that happens. Brightfield is a",
        "locator. Specimen health is not readable off its brightness.",
        "",
        "## Human review",
        "",
        "`human_reviewed: false`. Nothing here has been reviewed by a person.",
        "",
    ]
    path = assert_under_output_root(out_root / "COMPARABILITY.md", out_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out))
    return path


def print_open_questions(batch: dict[str, Any], classes: dict[str, dict[str, Any]],
                         class_ranges: dict[str, dict[str, Any]]) -> None:
    """Print the decisions this run could not make. Surfaced, never silently resolved."""
    refused = [(d, r["refusal"]) for d, r in class_ranges.items()
               if r["verdict"] == VERDICT_REFUSED]
    print()
    print("=" * 78)
    print("OPEN QUESTIONS -- surfaced, not resolved")
    print("=" * 78)
    print("1. THE ALLOWLIST NEEDS A HUMAN SIGNATURE.")
    print(f"   `ALLOWLIST_SIGNED_BY` is {ALLOWLIST_SIGNED_BY or 'None'}. The derived class key is")
    print(f"   only as good as the {len(ALLOWLIST_REASONS)} exclusions somebody certifies cannot")
    print("   change a pixel value. Read the list in any README section 6 and sign each one.")
    print("   Until then every panel is provisional and `human_reviewed` stays false.")
    print()
    print("2. IS THE RECORDED NumericalAperture A PHOTOMETRIC QUANTITY?")
    print(f"   One physical lens carries {batch['n_objective_names']} objective names across this")
    print("   file. The zoom-body explanation is consistent and unverified. Resolving it needs an")
    print("   acquisition this file does not contain: one field at two zoom settings, or a")
    print("   uniform fluorescent reference. Until then it partitions and never corrects.")
    print("   Do not let a caption pick a side.")
    print()
    if refused:
        print(f"3. {len(refused)} CLASS(ES) WERE REFUSED ON AN UNTUNED THRESHOLD.")
        for digest, refusal in refused:
            print(f"   {digest}: {refusal['gate']}, measured "
                  f"{_fmt(refusal['measured'], 4)} against threshold "
                  f"{_fmt(refusal['threshold'], 4)}")
        print("   Accept the refusal or derive the threshold from the batch's own distribution.")
        print("   Do not tune one to make a construct pass.")
    else:
        print("3. NO CLASS WAS REFUSED IN THIS RUN, so no refusal threshold was exercised on")
        print("   real data. Only the mutation tests establish that those gates can fire.")
    print()
    print("4. THE OTHER THRESHOLDS ARE ALSO UNTUNED:")
    print(f"   G1 saturation {G1_MAX_SATURATED_FRACTION:.0e}, G2 background "
          f"{G2_MAX_BACKGROUND_RATIO}, G3 flat field {G3_MAX_CORNER_RATIO},")
    print(f"   G4 minimum span {G4_MIN_SPAN_COUNTS} counts, G5 single-object share "
          f"{G5_MAX_SINGLE_OBJECT_SHARE:.0%},")
    print(f"   G6 clipped-low refuse {G6_MAX_CLIPPED_LOW:.0%}, vmax percentile "
          f"{VMAX_PERCENTILE}, corner fraction {CORNER_FRACTION}.")
    print("   All defensible, none derived. Revisit after the first real render and record any")
    print("   change.")
    print(f"   G7 clipped-high refuse {G7_MAX_CLIPPED_HIGH:.2%} is the exception: it sits between "
          "the")
    print("   0.0010002 this batch's 40 panels reach and the 0.001878 a minimum-instead-of-maximum")
    print("   ceiling produced on tbxta_image006. It bounds an arithmetic property of the vmax")
    print("   rule rather than a property of the specimens, so a new batch does not move it.")
    print()
    print("5. THE HEADLINE COMPARISON NEEDS A NEW IMAGING SESSION, NOT A BETTER RENDERER.")
    print("   Lock fluorescence exposure across every arm; lock the transmitted-light lamp; use")
    print("   one magnification and one zoom setting; run all arms in one session; interleave")
    print("   the arms so lamp drift does not align with an arm; image at least three specimens")
    print("   per arm; include one specimen without the reporter to measure the")
    print("   autofluorescence floor; shoot one uniform fluorescent field for flat-field")
    print("   correction. Locking exposure alone moves the comparison from refused to")
    print("   available. Somebody has to decide whether to reshoot before the deadline.")
    print()
    suspect = [(d, q) for d, r in class_ranges.items()
               for q in r.get("field_overlap", {}).get("pairs", [])
               if q["same_field_suspect"]]
    if suspect:
        print("5b. AT LEAST ONE CLASS HOLDS WHAT LOOKS LIKE ONE SPECIMEN TWICE.")
        for digest, pair in suspect:
            print(f"   {digest}: {pair['left']} against {pair['right']} correlate at "
                  f"ncc {pair['ncc']:+.3f}")
        print(f"   A correlation above {SAME_FIELD_SUSPECT_NCC} means the two members are the "
              "same field, so they are")
        print("   one specimen rather than two, and no metadata in this file distinguishes the")
        print("   two situations. Placing such a pair side by side would present a duplicate as")
        print("   a replicate. The threshold is untuned, so this flags and does not gate: a")
        print("   human has to decide which of the two it is.")
        print()
    print("6. SHOULD BRIGHTFIELD PANELS SHIP AT ALL?")
    print(f"   Brightfield reaches the container ceiling in {len(batch['bf_ceiling_series'])} "
          "series here. They")
    print("   are useful as locators and useless as measurements. This run ships them as SOLO")
    print("   locators; a human may prefer to withhold them.")
    print()
    print("7. NOTHING HERE HAS BEEN REVIEWED BY A PERSON. `human_reviewed` is false in every")
    print("   README, and no panel supports a claim until that changes.")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=("Render Leica .lif series to unannotated panels, one display range per "
                     "acquisition class."),
        epilog=("Panels are never comparable across acquisition classes. Run --selftest first: "
                "several tests drive a mutated input through a gate and require it to raise."),
    )
    parser.add_argument("--lif", type=Path, default=DEFAULT_LIF,
                        help="source Leica .lif (read-only)")
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT,
                        help="output root. Nothing outside it is ever written.")
    parser.add_argument("--curation", type=Path, default=DEFAULT_CURATION,
                        help="curation.csv, for the curated construct table and scored counts")
    parser.add_argument("--tracker", type=Path, default=None,
                        help="tracker workbook. Defaults to <lif base>/tracker/"
                             "Experiments_tracker.xlsx; gives lookup_alias its alias tier.")
    parser.add_argument("--construct", default=None,
                        help="render only this construct slug, resolved through the tracker. "
                             "The class partition always runs over every series in the file.")
    parser.add_argument("--selftest", action="store_true",
                        help="run every check, including the mutation tests, and exit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = parse_args(argv)
    if args.selftest:
        return run_selftests()

    lif_path = args.lif.resolve()
    out_root = args.out_root.resolve()
    if not lif_path.exists():
        print(f"no such .lif: {lif_path}")
        return 2
    # The .lif sits at <base>/raw_lif/<date>/x.lif on this batch, which is the
    # same convention the tracker default below reads, so the base is the raw root
    # for the second clause of the guard.
    refusal = refuse_raw_tree_output(out_root, lif_path.parent.parent.parent)
    if refusal is not None:
        print(refusal)
        return 2
    if lif_path.is_relative_to(out_root):
        print(f"refusing to run: the source {lif_path} sits inside the output root {out_root}")
        return 2

    tracker_path = args.tracker or (lif_path.parent.parent.parent
                                    / "tracker" / "Experiments_tracker.xlsx")
    out_root.mkdir(parents=True, exist_ok=True)
    return render_batch(lif_path, out_root, args.curation, tracker_path,
                        args.construct, args)


if __name__ == "__main__":
    sys.exit(main())
