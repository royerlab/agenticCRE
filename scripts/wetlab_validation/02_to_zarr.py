#!/usr/bin/env python3
"""Stage 2: convert the OME-TIFF FOVs in a manifest into multiscale OME-Zarr.

Reads the stage-1 manifest, and writes one OME-Zarr store per field of view so
a browser viewer can load a plane progressively instead of pulling a whole
z-stack. Each store holds a `CZYX` multiscale pyramid: full resolution as level
`0`, then one level per halving of Y and X.

Z is never downsampled. The viewer browses plane by plane, so every pyramid
level keeps every z-plane; only the lateral extent shrinks. The chunk shape
follows from the same access pattern: one chunk covers a Y/X tile of a single
z-plane of a single channel, so fetching one plane never transfers a second
channel.

There is no time axis. The acquisition holds no time series, and the stores
declare 4 axes (`C`, `Z`, `Y`, `X`) rather than padding a singleton `T`.

Pixels move plane by plane. One (channel, z) plane is read from the TIFF, written
to level 0, then halved repeatedly in memory to feed the smaller levels, so no
level of any FOV is ever held whole.

The z step comes from the manifest. In a multi-file OME series only the first
file carries the full OME-XML, so a later position can report no geometry of its
own. A position missing its z step inherits it from a sibling position of the
same acquisition, and the store records that it inherited under
`agenticcre_provenance` in `.zattrs`. A value that no sibling supplies stays
absent: the axis scale falls back to 1.0 and the store, the log and the summary
all say so. This script never invents a z step.

The lateral scale does NOT come from the manifest. The `pixel_size_um` the
acquisition reports is a stale Micro-Manager preset, and the scale written here
is measured from tile geometry instead -- see `LATERAL_CALIBRATION` below for the
derivation and the measurements. The lateral value matters downstream: stage 3
renders a micrometre spatial readout straight out of these
`coordinateTransformations`, so a wrong scale draws a wrong scale bar. Every
store records which of the two numbers it carries and where that number came
from, so a later reader can tell a measurement from a metadata value.

Reruns are cheap. A FOV whose store already exists is skipped unless `--force`
is passed. `--force` overwrites a store in place; nothing is ever deleted.
`--rewrite-scale` updates the coordinate transformations and the provenance of
stores that already exist without re-reading a single pixel.

Every conversion verifies itself. After writing a store, the script reads planes
back out of level 0 and compares them to the source TIFF pages. The sampled
plane indices are deliberately asymmetric: the middle plane of an odd stack is
the fixed point of a z-order reversal, so a check that samples only the middle
cannot detect one.

Usage:
    # Default manifest and output root
    python scripts/wetlab_validation/02_to_zarr.py

    # Explicit paths, and rewrite stores that already exist
    python scripts/wetlab_validation/02_to_zarr.py \
        --manifest /path/to/manifest.csv --out-root /path/to/zarr --force

    # Correct the scale metadata of existing stores, leaving the pixels alone
    python scripts/wetlab_validation/02_to_zarr.py --rewrite-scale

    # Compare every plane of every channel instead of a sample
    python scripts/wetlab_validation/02_to_zarr.py --verify full

    python scripts/wetlab_validation/02_to_zarr.py --log-level DEBUG
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import logging
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import tifffile
import zarr
from iohub import open_ome_zarr
from iohub.ngff_meta import AxisMeta, TransformationMeta


def _load_io_helpers() -> Any:
    """Import the sibling `_io.py` by file path.

    `import _io` cannot reach that file. `_io` is a CPython builtin -- the C
    accelerator behind the stdlib `io` -- and builtin modules outrank every
    `sys.path` entry, so a plain import silently returns the stdlib module and
    then fails on the first name it does not have. Loading by file location
    bypasses the builtin lookup.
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
probe_ome_tiff = _io.probe_ome_tiff

logger = logging.getLogger("wetlab_validation.to_zarr")

DEFAULT_MANIFEST = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/manifest.csv"
DEFAULT_OUT_ROOT = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/zarr"

# A level whose short side falls below this is not written: it buys no preview
# speed and costs another directory of tiny chunks.
DEFAULT_MIN_SHORT_SIDE = 256
# Upper bound on levels, so a future large mosaic cannot produce a deep pyramid
# by surprise.
DEFAULT_MAX_LEVELS = 6
# Y/X edge of one chunk. 512 keeps a level-0 tile near 512 KB at uint16, which
# is one reasonable browser fetch.
DEFAULT_TILE = 512

# Lateral scale, measured from tile geometry. This is NOT the acquisition's
# reported pixel size.
#
# The acquisition reports 0.14 um/px. That value is a stale Micro-Manager preset
# and it is wrong by about 5x. It also contradicts the data: at 0.14 um/px the
# 561.401 um stage offset between the two tbxta positions would be 4010 px, more
# than the 2048 px image height, so the two tiles could not overlap -- and they
# plainly do.
#
# Derivation. `tbxta/Pos0` and `tbxta/Pos1` sit at the same stage X (-3025.6 um)
# and differ in stage Y by 799.670 - 238.269 = 561.401 um. Normalised
# cross-correlation of the two tiles over candidate row shifts peaks at a shift
# of about 770 px, so the scale is 561.401 / 770 = 0.729 um/px. Against the 3.45
# um sensor pitch of the FLIR Oryx ORX-10G-51S5M (Sony IMX250) that is 4.73x
# magnification, which is a plausible objective.
#
# Four independent estimates of the shift, and the scale each implies:
#
#     768 px -> 0.7310 um/px   first review pass
#     770 px -> 0.7291 um/px   this script's GFP channel, level 0
#     774 px -> 0.7253 um/px   independent review reproduction
#     775 px -> 0.7244 um/px   this script's brightfield channel, level 0
#
# The correlation peak is broad, so the spread across methods is the real
# uncertainty: 0.73 +/- 0.01 um/px. The stored value is quoted to two significant
# figures because the third is not supported by that spread.
LATERAL_PIXEL_SIZE_UM = 0.73
LATERAL_PIXEL_SIZE_TOLERANCE_UM = 0.01

# Written verbatim into every store, so the number in `coordinateTransformations`
# can always be traced back to how it was obtained.
LATERAL_CALIBRATION: dict[str, Any] = {
    "value_um_per_px": LATERAL_PIXEL_SIZE_UM,
    "tolerance_um_per_px": LATERAL_PIXEL_SIZE_TOLERANCE_UM,
    "origin": "inferred from tile geometry; NOT read from the acquisition metadata",
    "method": (
        "Normalised cross-correlation of the two tbxta stage positions over candidate "
        "row shifts. The positions share a stage X and differ in stage Y by 561.401 um "
        "(799.670 - 238.269), so the scale is 561.401 divided by the shift in pixels."
    ),
    "stage_offset_um": 561.401,
    "shift_px_estimates": [768, 770, 774, 775],
    "implied_um_per_px": [0.7310, 0.7291, 0.7253, 0.7244],
    "magnification": 4.73,
    "camera": "FLIR Oryx ORX-10G-51S5M (Sony IMX250), 3.45 um sensor pitch",
    "superseded_metadata_value_um_per_px": 0.14,
    "superseded_reason": (
        "Stale Micro-Manager preset, wrong by about 5x. At 0.14 um/px the 561.401 um "
        "stage offset would exceed the 2048 px image height and the tiles could not "
        "overlap, yet they overlap by roughly 770 px."
    ),
    "caveat": (
        "This is an inferred calibration, not a traceable one. Confirm against a stage "
        "micrometer before publishing a measured distance."
    ),
}


# --------------------------------------------------------------------------
# Manifest
# --------------------------------------------------------------------------


def _optional_float(text: str | None) -> float | None:
    """Parse a manifest number, treating an empty cell as absent."""
    if text is None or not str(text).strip():
        return None
    try:
        return float(text)
    except ValueError:
        return None


def read_manifest(manifest_path: Path) -> list[dict[str, Any]]:
    """Return the manifest rows in file order.

    Raises FileNotFoundError when the manifest is missing, and ValueError when
    it holds no rows or lacks the columns this stage needs.
    """
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest is not a file: {manifest_path}")

    with open(manifest_path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        raise ValueError(f"manifest holds no rows: {manifest_path}")

    required = {"arm", "embryo", "position", "path", "channel_names"}
    missing = required - set(rows[0])
    if missing:
        raise ValueError(f"manifest lacks the column(s) {sorted(missing)}: {manifest_path}")
    return rows


def store_name(row: dict[str, Any]) -> str:
    """Build a store name that keeps date, arm, embryo and position readable.

    The path is the only index the later stages get, so every field they group
    by has to survive in it.
    """
    parts = [
        str(row.get("date") or "nodate"),
        str(row.get("arm") or "noarm"),
        str(row.get("embryo") or "noembryo"),
        str(row.get("position") or "nopos"),
    ]
    return "_".join(p.replace("/", "-").replace(" ", "-") for p in parts) + ".zarr"


def resolve_geometry(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fill each row's missing pixel size and z step from an acquisition sibling.

    Only the first file of a multi-file OME series carries the full OME-XML, so
    a later position can arrive with no geometry of its own. Positions of one
    acquisition share a stage and a z-stack, so a sibling's value is the right
    source. Returns one record per row with the resolved values and a note
    naming where each came from.
    """
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (str(row.get("date") or ""), str(row.get("arm") or ""), str(row.get("embryo") or ""))
        groups.setdefault(key, []).append(row)

    resolved: list[dict[str, Any]] = []
    for row in rows:
        key = (str(row.get("date") or ""), str(row.get("arm") or ""), str(row.get("embryo") or ""))
        record: dict[str, Any] = {"row": row, "notes": []}

        for field in ("pixel_size_um", "z_step_um"):
            own = _optional_float(row.get(field))
            if own is not None:
                record[field] = own
                record[f"{field}_source"] = "own manifest row"
                continue

            donor = next(
                (
                    sibling
                    for sibling in groups[key]
                    if sibling is not row and _optional_float(sibling.get(field)) is not None
                ),
                None,
            )
            if donor is not None:
                record[field] = _optional_float(donor.get(field))
                origin = f"inherited from {donor.get('position') or '?'} of the same acquisition"
                record[f"{field}_source"] = origin
                record["notes"].append(f"{field} {origin} ({record[field]:g})")
            else:
                record[field] = None
                record[f"{field}_source"] = "unavailable"
                record["notes"].append(
                    f"{field} is unavailable in this row and in every sibling; "
                    "the axis scale falls back to 1.0 and carries no physical meaning"
                )
        resolved.append(record)
    return resolved


# --------------------------------------------------------------------------
# Pyramid geometry
# --------------------------------------------------------------------------


def pyramid_shapes(
    base_yx: tuple[int, int],
    min_short_side: int = DEFAULT_MIN_SHORT_SIDE,
    max_levels: int = DEFAULT_MAX_LEVELS,
) -> list[tuple[int, int]]:
    """Return the Y/X shape of every pyramid level, level 0 first.

    Each level halves Y and X, rounding up. Levels stop once the short side
    would fall below `min_short_side`; level 0 is always present even when it is
    already smaller than that.
    """
    shapes = [base_yx]
    while len(shapes) < max_levels:
        y, x = shapes[-1]
        candidate = (-(-y // 2), -(-x // 2))
        if min(candidate) < min_short_side:
            break
        shapes.append(candidate)
    return shapes


def level_chunks(level_yx: tuple[int, int], tile: int) -> tuple[int, int, int, int]:
    """Return the CZYX chunk shape for one level.

    One chunk holds a Y/X tile of a single z-plane of a single channel. Chunking
    across C would make a viewer fetch the brightfield to show the GFP.
    """
    return (1, 1, min(tile, level_yx[0]), min(tile, level_yx[1]))


def downsample_2x(plane: np.ndarray) -> np.ndarray:
    """Halve a 2-D plane by averaging 2x2 blocks, rounding to the input dtype.

    An odd extent is padded by repeating the edge line, so the final block
    averages real pixels. Zero padding would darken the last row or column, and
    cropping would drop it.
    """
    pad_y = plane.shape[0] % 2
    pad_x = plane.shape[1] % 2
    if pad_y or pad_x:
        plane = np.pad(plane, ((0, pad_y), (0, pad_x)), mode="edge")

    height, width = plane.shape
    blocks = plane.reshape(height // 2, 2, width // 2, 2).astype(np.float32)
    averaged = blocks.mean(axis=(1, 3))
    if np.issubdtype(plane.dtype, np.integer):
        info = np.iinfo(plane.dtype)
        return np.clip(np.rint(averaged), info.min, info.max).astype(plane.dtype)
    return averaged.astype(plane.dtype)


# --------------------------------------------------------------------------
# Conversion
# --------------------------------------------------------------------------


def scale_for_level(
    level: int, axial_scale: float, lateral_scale: float
) -> list[TransformationMeta]:
    """Return the CZYX scale transformation for one pyramid level.

    Only Y and X shrink with the level, because only Y and X are downsampled. The
    z spacing is the same physical step at every level.
    """
    factor = 2**level
    return [
        TransformationMeta(
            type="scale",
            scale=[1.0, axial_scale, lateral_scale * factor, lateral_scale * factor],
        )
    ]


def build_provenance(
    record: dict[str, Any],
    axes: str,
    header_shape: str,
    n_z: int,
    axial_scale: float,
    lateral_scale: float,
) -> dict[str, Any]:
    """Build the `agenticcre_provenance` block written into a store's `.zattrs`.

    The block has to let a reader tell a measured number from a metadata one, so
    it names the origin of each scale and keeps the rejected metadata value
    beside the value actually written.
    """
    row = record["row"]
    z_step = record["z_step_um"]
    return {
        "source_tiff": str(row["path"]),
        "arm": row.get("arm") or "",
        "embryo": row.get("embryo") or "",
        "position": row.get("position") or "",
        "date": row.get("date") or "",
        "source_axes": axes,
        "source_shape": header_shape,
        # Lateral: measured here, not read from the file.
        "lateral_scale_um_per_px": lateral_scale,
        "lateral_scale_origin": "inferred from tile geometry, NOT acquisition metadata",
        "lateral_calibration": LATERAL_CALIBRATION,
        "manifest_pixel_size_um": record["pixel_size_um"],
        "manifest_pixel_size_um_status": (
            "rejected as a stale Micro-Manager preset; see lateral_calibration"
        ),
        # Axial: read from the manifest.
        "z_step_um": z_step,
        "z_step_um_source": record["z_step_um_source"],
        "z_planes": n_z,
        # An n-plane stack spans (n-1) steps, not n: the first plane sits at 0.
        "z_span_um": None if z_step is None else (n_z - 1) * z_step,
        "z_span_um_definition": "(z_planes - 1) * z_step_um; the first plane sits at zero",
        "notes": list(record["notes"]),
        "manifest_warnings": row.get("warnings") or "",
    }


def guard_output_path(out_path: Path, out_root: Path) -> None:
    """Refuse to hand anything but this pipeline's own store to an overwrite.

    `--force` opens the store with zarr's `w` mode, and that mode clears the
    directory it is given. These checks bound what it can ever reach: a direct
    child of the output root, named `*.zarr`, and -- when it already exists -- a
    real directory holding a `.zgroup`. A symlink, a nested path or a directory
    that is not a zarr store raises instead of being cleared.

    Raises ValueError when any check fails.
    """
    resolved = out_path.resolve()
    root = out_root.resolve()

    if resolved.parent != root:
        raise ValueError(f"store path {resolved} is not a direct child of {root}")
    if resolved.suffix != ".zarr":
        raise ValueError(f"store path {resolved} does not end in .zarr")

    if out_path.is_symlink():
        raise ValueError(f"store path {out_path} is a symlink; refusing to write through it")
    if resolved.exists():
        if not resolved.is_dir():
            raise ValueError(f"store path {resolved} exists and is not a directory")
        if not (resolved / ".zgroup").is_file():
            raise ValueError(
                f"store path {resolved} exists but holds no .zgroup, so it is not a zarr "
                "store this stage wrote; refusing to overwrite it"
            )


def _axis_index(axes: str, axis: str) -> int | None:
    return axes.index(axis) if axis in axes else None


def _plane_selector(axes: str, channel: int, z_plane: int) -> tuple[Any, ...]:
    """Index one (channel, z) plane out of an array laid out as `axes`.

    The layout is read from the file rather than assumed, so a CYX or ZCYX file
    both work and a future CZYX ordering needs no change here.
    """
    selector: list[Any] = [slice(None)] * len(axes)
    c_index = _axis_index(axes, "C")
    z_index = _axis_index(axes, "Z")
    if c_index is not None:
        selector[c_index] = channel
    if z_index is not None:
        selector[z_index] = z_plane
    return tuple(selector)


def convert_fov(
    record: dict[str, Any],
    out_path: Path,
    tile: int = DEFAULT_TILE,
    min_short_side: int = DEFAULT_MIN_SHORT_SIDE,
    max_levels: int = DEFAULT_MAX_LEVELS,
    overwrite: bool = False,
    lateral_um: float = LATERAL_PIXEL_SIZE_UM,
    verify: str = "sample",
) -> dict[str, Any]:
    """Write one FOV as a multiscale OME-Zarr store and return a summary.

    `lateral_um` is the measured lateral scale in micrometres per pixel. It is
    not read from the manifest: the acquisition's reported pixel size is a stale
    preset, and `LATERAL_CALIBRATION` records where the measured value came from.

    `overwrite` selects zarr's `w` mode, which clears an existing store. It is
    only reached from `--force`, and only after `guard_output_path` has bounded
    the path. Without it the store opens `w-` and a pre-existing path raises,
    which keeps the ordinary run unable to clear anything.

    Raises OSError when the source TIFF cannot be read, and ValueError when the
    file has no Y/X plane to write or when the round-trip check fails.
    """
    row = record["row"]
    tiff_path = Path(row["path"])
    label = f"{row.get('arm')}/{row.get('embryo')}/{row.get('position')}"

    # The header, not the manifest string, decides the array layout: a manifest
    # can go stale against the files it describes.
    header = probe_ome_tiff(tiff_path)
    axes = header["axes"] or ""
    shape = header["shape"] or ()
    if "Y" not in axes or "X" not in axes:
        raise ValueError(f"{tiff_path} declares axes {axes!r} with no Y/X plane")
    if "T" in axes and shape[axes.index("T")] > 1:
        raise ValueError(
            f"{tiff_path} declares {shape[axes.index('T')]} time points; "
            "this stage writes CZYX stores and would drop them"
        )

    n_channels = shape[axes.index("C")] if "C" in axes else 1
    n_z = shape[axes.index("Z")] if "Z" in axes else 1
    height = shape[axes.index("Y")]
    width = shape[axes.index("X")]
    dtype = np.dtype(header["dtype"])

    manifest_shape = str(row.get("shape") or "")
    header_shape = "x".join(str(n) for n in shape)
    if manifest_shape and manifest_shape != header_shape:
        logger.warning(
            "%s: manifest says shape %s but the header says %s; using the header",
            label,
            manifest_shape,
            header_shape,
        )

    channel_names = [name for name in str(row.get("channel_names") or "").split("|") if name]
    if len(channel_names) != n_channels:
        logger.warning(
            "%s: manifest names %d channel(s) for %d channel(s); falling back to the header",
            label,
            len(channel_names),
            n_channels,
        )
        channel_names = [name for name in header["channel_names"] if name]
    if len(channel_names) != n_channels:
        channel_names = [f"channel_{index}" for index in range(n_channels)]
        logger.warning("%s: no usable channel names; wrote %s", label, channel_names)

    # The lateral scale is the measured one, not the manifest's stale preset.
    # Stage 3 renders a micrometre readout straight out of these transformations.
    lateral_scale = lateral_um
    z_step = record["z_step_um"]
    # A missing z step becomes 1.0 rather than 0.0: a zero scale is not a valid
    # coordinate transformation, and the provenance block records the absence.
    axial_scale = z_step if z_step is not None else 1.0

    shapes_yx = pyramid_shapes((height, width), min_short_side, max_levels)
    axes_meta = [
        AxisMeta(name="C", type="channel"),
        AxisMeta(name="Z", type="space", unit="micrometer"),
        AxisMeta(name="Y", type="space", unit="micrometer"),
        AxisMeta(name="X", type="space", unit="micrometer"),
    ]

    logger.info(
        "%s: %s %s %s -> %d level(s) %s",
        label,
        axes,
        header_shape,
        dtype,
        len(shapes_yx),
        [f"{y}x{x}" for y, x in shapes_yx],
    )

    started = time.time()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open_ome_zarr(
        out_path,
        layout="fov",
        mode="w" if overwrite else "w-",
        channel_names=channel_names,
        axes=axes_meta,
    ) as position:
        arrays = []
        for level, (level_y, level_x) in enumerate(shapes_yx):
            arrays.append(
                position.create_zeros(
                    name=str(level),
                    shape=(n_channels, n_z, level_y, level_x),
                    dtype=dtype,
                    chunks=level_chunks((level_y, level_x), tile),
                    transform=scale_for_level(level, axial_scale, lateral_scale),
                )
            )

        # One plane at a time: read it, write level 0, then halve it forward
        # through the smaller levels. No level is ever held whole.
        with tifffile.TiffFile(tiff_path, _multifile=False) as tif:
            source = zarr.open(tif.series[0].aszarr(), mode="r")
            for channel in range(n_channels):
                for z_plane in range(n_z):
                    plane = np.asarray(source[_plane_selector(axes, channel, z_plane)])
                    arrays[0][channel, z_plane] = plane
                    for level in range(1, len(arrays)):
                        plane = downsample_2x(plane)
                        arrays[level][channel, z_plane] = plane

        position.zattrs["agenticcre_provenance"] = build_provenance(
            record, axes, header_shape, n_z, axial_scale, lateral_scale
        )

    checked = verify_round_trip(out_path, tiff_path, axes, n_channels, n_z, verify)

    elapsed = time.time() - started
    return {
        "label": label,
        "path": out_path,
        "levels": [(n_channels, n_z, y, x) for y, x in shapes_yx],
        "dtype": str(dtype),
        "channel_names": channel_names,
        "lateral_scale_um_per_px": lateral_scale,
        "z_step_um": z_step,
        "z_span_um": None if z_step is None else (n_z - 1) * z_step,
        "planes_checked": checked,
        "notes": list(record["notes"]),
        "seconds": elapsed,
    }


def _tiff_page_index(axes: str, shape: tuple[int, ...], channel: int, z_plane: int) -> int:
    """Flat TIFF page index of one (channel, z) plane.

    Pages run in C order over the axes that are not Y or X. This walks the page
    chain rather than the array view the writer used, so the check does not lean
    on the same indexing it is meant to test.
    """
    non_plane = [ax for ax in axes if ax not in ("Y", "X")]
    dims = [shape[axes.index(ax)] for ax in non_plane]
    coord = [z_plane if ax == "Z" else channel for ax in non_plane]
    return int(np.ravel_multi_index(coord, dims)) if dims else 0


def sample_plane_indices(n_z: int) -> list[int]:
    """Pick z indices for the sampled round-trip check.

    Deliberately asymmetric. The middle plane of an odd stack is the fixed point
    of a z-order reversal, so a check that samples only the middle passes whether
    or not the stack was reversed. These indices are not symmetric about the
    centre, so a reversal moves at least one of them.
    """
    candidates = [0, 1, n_z // 3, n_z - 2, n_z - 1]
    return sorted({index for index in candidates if 0 <= index < n_z})


def verify_round_trip(
    store_path: Path,
    tiff_path: Path,
    axes: str,
    n_channels: int,
    n_z: int,
    mode: str = "sample",
) -> int:
    """Compare planes in the written store against the source TIFF.

    Reads level 0 back out of the store and requires it to equal the TIFF page
    exactly. Returns the number of planes compared, 0 when `mode` is `off`.

    Raises ValueError on the first plane that differs, so a corrupt store is
    never reported as written.
    """
    if mode == "off":
        return 0

    z_indices = list(range(n_z)) if mode == "full" else sample_plane_indices(n_z)

    with tifffile.TiffFile(tiff_path, _multifile=False) as tif:
        series = tif.series[0]
        source_shape = tuple(int(n) for n in series.shape)
        with open_ome_zarr(store_path, mode="r") as position:
            level_zero = position["0"]
            for channel in range(n_channels):
                for z_plane in z_indices:
                    page = _tiff_page_index(axes, source_shape, channel, z_plane)
                    expected = series.pages[page].asarray()
                    written = np.asarray(level_zero[channel, z_plane])
                    if not np.array_equal(written, expected):
                        raise ValueError(
                            f"round trip failed for channel {channel} z {z_plane} "
                            f"(TIFF page {page}) of {store_path.name}"
                        )

    return len(z_indices) * n_channels


def rewrite_scale(record: dict[str, Any], out_path: Path, lateral_um: float) -> dict[str, Any]:
    """Rewrite one existing store's scale metadata, leaving the pixels alone.

    Updates the `coordinateTransformations` of every pyramid level and replaces
    the provenance block. Opens the store `r+`, so it can neither create nor
    clear one.

    Raises FileNotFoundError when the store is missing, and ValueError when its
    metadata cannot be read.
    """
    row = record["row"]
    label = f"{row.get('arm')}/{row.get('embryo')}/{row.get('position')}"
    if not (out_path / ".zgroup").is_file():
        raise FileNotFoundError(f"no zarr store at {out_path}")

    z_step = record["z_step_um"]
    axial_scale = z_step if z_step is not None else 1.0

    started = time.time()
    with open_ome_zarr(out_path, mode="r+") as position:
        levels = [key for key, _ in position.images()]
        n_channels, n_z = position["0"].shape[0], position["0"].shape[1]
        before = list(position.scale)
        for key in levels:
            position.set_transform(key, scale_for_level(int(key), axial_scale, lateral_um))
        header_shape = str(
            dict(position.zattrs).get("agenticcre_provenance", {}).get("source_shape", "")
        )
        source_axes = str(
            dict(position.zattrs).get("agenticcre_provenance", {}).get("source_axes", "")
        )
        position.zattrs["agenticcre_provenance"] = build_provenance(
            record, source_axes, header_shape, n_z, axial_scale, lateral_um
        )
        after = list(position.scale)

    logger.info("%s: scale %s -> %s across %d level(s)", label, before, after, len(levels))
    return {
        "label": label,
        "path": out_path,
        "levels": [(n_channels, n_z)],
        "dtype": "",
        "channel_names": [],
        "lateral_scale_um_per_px": lateral_um,
        "z_step_um": z_step,
        "z_span_um": None if z_step is None else (n_z - 1) * z_step,
        "planes_checked": 0,
        "scale_before": before,
        "scale_after": after,
        "notes": list(record["notes"]),
        "seconds": time.time() - started,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--manifest",
        default=DEFAULT_MANIFEST,
        help=f"stage-1 manifest CSV (default: {DEFAULT_MANIFEST})",
    )
    parser.add_argument(
        "--out-root",
        default=DEFAULT_OUT_ROOT,
        help=f"directory to write the stores into (default: {DEFAULT_OUT_ROOT})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="rewrite a store that already exists (default: skip it)",
    )
    parser.add_argument(
        "--rewrite-scale",
        action="store_true",
        help="update the scale metadata and provenance of existing stores without "
        "re-reading any pixels, then exit",
    )
    parser.add_argument(
        "--lateral-um",
        type=float,
        default=LATERAL_PIXEL_SIZE_UM,
        help="measured lateral scale in um per pixel "
        f"(default: {LATERAL_PIXEL_SIZE_UM}, inferred from tile geometry)",
    )
    parser.add_argument(
        "--verify",
        choices=["sample", "full", "off"],
        default="sample",
        help="round-trip check after writing: asymmetric sample of planes, every "
        "plane, or none (default: sample)",
    )
    parser.add_argument(
        "--tile",
        type=int,
        default=DEFAULT_TILE,
        help=f"Y/X edge of one chunk in pixels (default: {DEFAULT_TILE})",
    )
    parser.add_argument(
        "--min-short-side",
        type=int,
        default=DEFAULT_MIN_SHORT_SIDE,
        help=f"stop the pyramid below this short side (default: {DEFAULT_MIN_SHORT_SIDE})",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="logging verbosity (default: INFO)",
    )
    return parser.parse_args(argv)


def print_summary(
    written: list[dict[str, Any]],
    skipped: list[tuple[str, Path]],
    failures: list[tuple[str, str]],
    out_root: Path,
) -> None:
    """Print the operator-facing summary."""
    print()
    print(f"Output root: {out_root}")
    print(f"Written: {len(written)}   Skipped: {len(skipped)}   Failed: {len(failures)}")

    if written:
        print()
        for entry in written:
            print(f"  {entry['label']}")
            print(f"    store    {entry['path'].name}")
            if entry["channel_names"]:
                print(f"    channels {entry['channel_names']}")
            levels = "  ".join("x".join(str(n) for n in shape) for shape in entry["levels"])
            print(f"    levels   {levels}   ({entry['dtype']})")
            spacing_z = "unavailable" if entry["z_step_um"] is None else f"{entry['z_step_um']:g} um"
            span = "unavailable" if entry["z_span_um"] is None else f"{entry['z_span_um']:g} um"
            print(
                f"    spacing  z step {spacing_z} (stack spans {span}), "
                f"lateral {entry['lateral_scale_um_per_px']:g} um/px measured"
            )
            if "scale_before" in entry:
                print(f"    scale    {entry['scale_before']} -> {entry['scale_after']}")
            if entry["planes_checked"]:
                print(f"    verified {entry['planes_checked']} plane(s) against the source TIFF")
            print(f"    took     {entry['seconds']:.1f}s")
            for note in entry["notes"]:
                print(f"    note     {note}")

    if skipped:
        print()
        print("Skipped (store exists; pass --force to rewrite):")
        for label, path in skipped:
            print(f"  {label:<34} {path.name}")

    if failures:
        print()
        print("=" * 78)
        print(f"ERROR: {len(failures)} FOV(s) failed")
        print("=" * 78)
        for label, message in failures:
            print(f"  {label}: {message}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    manifest_path = Path(args.manifest)
    out_root = Path(args.out_root)

    try:
        rows = read_manifest(manifest_path)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("%s", exc)
        return 1

    records = resolve_geometry(rows)

    written: list[dict[str, Any]] = []
    skipped: list[tuple[str, Path]] = []
    failures: list[tuple[str, str]] = []

    if args.lateral_um != LATERAL_PIXEL_SIZE_UM:
        logger.warning(
            "lateral scale overridden to %g um/px (built-in measurement is %g)",
            args.lateral_um,
            LATERAL_PIXEL_SIZE_UM,
        )

    for record in records:
        row = record["row"]
        label = f"{row.get('arm')}/{row.get('embryo')}/{row.get('position')}"
        out_path = out_root / store_name(row)

        # Metadata-only mode: touch the transformations, never the pixels.
        if args.rewrite_scale:
            try:
                written.append(rewrite_scale(record, out_path, args.lateral_um))
            except (OSError, ValueError, KeyError) as exc:
                logger.error("%s: %s", label, exc)
                failures.append((label, str(exc)))
            continue

        exists = out_path.exists()
        if exists and not args.force:
            logger.info("%s: store exists, skipping %s", label, out_path.name)
            skipped.append((label, out_path))
            continue

        try:
            guard_output_path(out_path, out_root)
            if exists:
                logger.warning("%s: --force rewrites %s in place", label, out_path.name)
            written.append(
                convert_fov(
                    record,
                    out_path,
                    tile=args.tile,
                    min_short_side=args.min_short_side,
                    max_levels=DEFAULT_MAX_LEVELS,
                    overwrite=args.force,
                    lateral_um=args.lateral_um,
                    verify=args.verify,
                )
            )
        except (OSError, ValueError, KeyError) as exc:
            logger.error("%s: %s", label, exc)
            failures.append((label, str(exc)))

    print_summary(written, skipped, failures, out_root)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
