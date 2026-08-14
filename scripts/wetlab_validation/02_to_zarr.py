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

Geometry comes from the manifest, not from the TIFF header. In a multi-file OME
series only the first file carries the full OME-XML, so a later position such as
`tbxta/Pos1` reports no pixel size at all. A position missing its own geometry
inherits it from a sibling position of the same acquisition, and the store
records that it inherited under `agenticcre_provenance` in `.zattrs`. A value
that no sibling supplies stays absent: the axis scale falls back to 1.0 and the
store, the log and the summary all say so. This script never invents a spacing.

    Warning: the lateral `pixel_size_um` in the manifest is suspect. A 20 um
    z-step beside a 0.14 um lateral pixel is internally inconsistent, and
    Micro-Manager often writes a stale calibration. The value is copied into the
    store metadata as given. No behaviour here depends on it being correct, and
    nothing downstream should measure a lateral distance until it is confirmed.

Reruns are cheap. A FOV whose store already exists is skipped unless `--force`
is passed. `--force` overwrites a store in place; nothing is ever deleted.

Usage:
    # Default manifest and output root
    python scripts/wetlab_validation/02_to_zarr.py

    # Explicit paths, and rewrite stores that already exist
    python scripts/wetlab_validation/02_to_zarr.py \
        --manifest /path/to/manifest.csv --out-root /path/to/zarr --force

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
) -> dict[str, Any]:
    """Write one FOV as a multiscale OME-Zarr store and return a summary.

    `overwrite` selects zarr's `w` mode, which clears an existing store. It is
    only reached from `--force`, and only after `guard_output_path` has bounded
    the path. Without it the store opens `w-` and a pre-existing path raises,
    which keeps the ordinary run unable to clear anything.

    Raises OSError when the source TIFF cannot be read, and ValueError when the
    file has no Y/X plane to write.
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

    pixel_size = record["pixel_size_um"]
    z_step = record["z_step_um"]
    # A missing spacing becomes 1.0 rather than 0.0: a zero scale is not a valid
    # coordinate transformation, and the provenance block records the absence.
    lateral_scale = pixel_size if pixel_size is not None else 1.0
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
            factor = 2**level
            transform = [
                TransformationMeta(
                    type="scale",
                    scale=[1.0, axial_scale, lateral_scale * factor, lateral_scale * factor],
                )
            ]
            arrays.append(
                position.create_zeros(
                    name=str(level),
                    shape=(n_channels, n_z, level_y, level_x),
                    dtype=dtype,
                    chunks=level_chunks((level_y, level_x), tile),
                    transform=transform,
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

        provenance = {
            "source_tiff": str(tiff_path),
            "arm": row.get("arm") or "",
            "embryo": row.get("embryo") or "",
            "position": row.get("position") or "",
            "date": row.get("date") or "",
            "source_axes": axes,
            "source_shape": header_shape,
            "pixel_size_um": pixel_size,
            "pixel_size_um_source": record["pixel_size_um_source"],
            "z_step_um": z_step,
            "z_step_um_source": record["z_step_um_source"],
            "pixel_size_um_caveat": (
                "Lateral pixel size is suspect: a 20 um z-step beside a sub-micron lateral "
                "pixel is internally inconsistent, and Micro-Manager may have written a stale "
                "calibration. Confirm before measuring any lateral distance."
            ),
            "notes": list(record["notes"]),
            "manifest_warnings": row.get("warnings") or "",
        }
        position.zattrs["agenticcre_provenance"] = provenance

    elapsed = time.time() - started
    return {
        "label": label,
        "path": out_path,
        "levels": [(n_channels, n_z, y, x) for y, x in shapes_yx],
        "dtype": str(dtype),
        "channel_names": channel_names,
        "pixel_size_um": pixel_size,
        "z_step_um": z_step,
        "notes": list(record["notes"]),
        "seconds": elapsed,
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
            print(f"    channels {entry['channel_names']}")
            levels = "  ".join("x".join(str(n) for n in shape) for shape in entry["levels"])
            print(f"    levels   {levels}   ({entry['dtype']})")
            spacing_z = "unavailable" if entry["z_step_um"] is None else f"{entry['z_step_um']:g} um"
            spacing_yx = (
                "unavailable" if entry["pixel_size_um"] is None else f"{entry['pixel_size_um']:g} um"
            )
            print(f"    spacing  z {spacing_z}, lateral {spacing_yx}")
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

    for record in records:
        row = record["row"]
        label = f"{row.get('arm')}/{row.get('embryo')}/{row.get('position')}"
        out_path = out_root / store_name(row)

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
                )
            )
        except (OSError, ValueError, KeyError) as exc:
            logger.error("%s: %s", label, exc)
            failures.append((label, str(exc)))

    print_summary(written, skipped, failures, out_root)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
