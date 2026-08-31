#!/usr/bin/env python3
"""Stage 1: probe a raw Micro-Manager tree and write an FOV manifest.

Walks the raw acquisition tree, reads the OME-XML header of every OME-TIFF
without touching pixel data, parses the Micro-Manager `_metadata.txt` sidecars,
and writes one CSV row per field of view. `Pos0` and `Pos1` are stage
positions, so a two-position folder yields two rows for the same embryo.

The axis layout is discovered rather than assumed: CYX, CZYX, TCYX and TCZYX
all pass through unchanged, and the `axes` column records what each file
actually declares.

Geometry is resolved per FOV from the OME-XML, then from the Micro-Manager
sidecar, then from a sibling FOV in the same folder. The fallbacks matter: in a
multi-file OME series only the first file carries a complete Pixels element, so
the second stage position arrives with no pixel size or z step of its own. Every
`warnings` entry names the source that was used.

Two gates run after the manifest is built. A gate that fires prints a loud
warning and writes a marker into the `warnings` column, but does not stop the
script -- the operator needs the whole manifest to decide what to do.

    Gate 1  Exposure or binning differs across arms, which voids any
            cross-embryo intensity comparison.
    Gate 2  Channel roles could not be resolved from the channel names.

A separate calibration notice fires when the z step is more than 20x the lateral
pixel size, which means the lateral calibration is probably stale. It is a
notice, not a gate: it reports a value to verify, not a reason to stop.

The exit status is non-zero only on a real error: no files found, or a TIFF
that cannot be read. An unreadable TIFF still leaves the rest of the manifest
on disk before the script exits.

Usage:
    # Default raw root and manifest location
    python scripts/wetlab_validation/01_probe.py

    # Explicit paths
    python scripts/wetlab_validation/01_probe.py \
        --raw-root /path/to/raw --out /path/to/manifest.csv

    python scripts/wetlab_validation/01_probe.py --log-level DEBUG
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import logging
import sys
from pathlib import Path
from typing import Any


def _load_io_helpers() -> Any:
    """Import the sibling `_io.py` by file path.

    `import _io` cannot reach that file. `_io` is a CPython builtin -- the C
    accelerator behind the stdlib `io` -- and builtin modules outrank every
    `sys.path` entry, so a plain import silently returns the stdlib module and
    then fails on the first name it does not have. Loading by file location
    bypasses the builtin lookup. Every later stage that imports these helpers
    needs the same shim.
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
check_calibration_plausibility = _io.check_calibration_plausibility
classify_channels = _io.classify_channels
discover_fovs = _io.discover_fovs
parse_mm_metadata = _io.parse_mm_metadata
probe_ome_tiff = _io.probe_ome_tiff

logger = logging.getLogger("wetlab_validation.probe")

DEFAULT_RAW_ROOT = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/raw"

MANIFEST_COLUMNS = [
    "date",
    "arm",
    "embryo",
    "position",
    "path",
    "axes",
    "shape",
    "dtype",
    "n_channels",
    "channel_names",
    "bf_channel_index",
    "gfp_channel_index",
    "pixel_size_um",
    "z_step_um",
    "time_interval_s",
    "exposure_ms_per_channel",
    "binning",
    "objective",
    "warnings",
]

GATE_EXPOSURE = "GATE:exposure_or_binning_mismatch_across_arms"
GATE_ROLES = "GATE:channel_roles_unresolved"


def _format_exposure(exposures: dict[str, float]) -> str:
    """Render exposures as `Name=ms|Name=ms`, ordered so arms compare directly."""
    if not exposures:
        return ""
    return "|".join(f"{name}={value:g}" for name, value in sorted(exposures.items()))


def _format_shape(shape: tuple[int, ...] | None) -> str:
    """Render a shape as `3x2x5x64x64`, which pairs with the axes string."""
    return "x".join(str(n) for n in shape) if shape else ""


def _format_number(value: float | None) -> str:
    return "" if value is None else f"{value:g}"


def build_row(fov: dict[str, Any]) -> dict[str, Any]:
    """Probe one FOV and return a manifest row plus the values the gates need.

    Raises OSError when the TIFF cannot be read; the caller treats that as a
    real error.
    """
    tiff_path = fov["path"]
    warnings = list(fov["warnings"])

    header = probe_ome_tiff(tiff_path)
    warnings.extend(header["warnings"])

    metadata = parse_mm_metadata(fov["metadata_path"]) if fov["metadata_path"] else None
    if metadata is None:
        warnings.append("no metadata sidecar parsed; exposure, binning and objective are unknown")
        metadata = {
            "exposure_ms_per_channel": {},
            "binning": None,
            "objective": None,
            "channel_names": [],
            "declared_counts": {},
            "pixel_size_um": None,
            "warnings": [],
        }
    else:
        warnings.extend(metadata["warnings"])

    # Channel names: the OME-XML is authoritative, the sidecar is the fallback.
    channel_names = [n for n in header["channel_names"] if n]
    if not channel_names and metadata["channel_names"]:
        channel_names = [n for n in metadata["channel_names"] if n]
        warnings.append("channel names came from the metadata sidecar, not the OME-XML")

    roles = classify_channels(channel_names)
    if not roles["confident"]:
        warnings.append(f"channel roles unresolved: {roles['ambiguity']}")

    # Cross-check the declared counts against the header.
    declared = metadata["declared_counts"]
    axes = header["axes"] or ""
    shape = header["shape"] or ()
    for axis, label in (("T", "frames"), ("Z", "slices"), ("C", "channels")):
        if label not in declared:
            continue
        actual = shape[axes.index(axis)] if axis in axes else 1
        if declared[label] != actual:
            warnings.append(
                f"metadata declares {label}={declared[label]} but the header has {axis}={actual}"
            )

    geometry = resolve_geometry(header, metadata, axes, warnings)

    row = {
        "date": fov["date"] or "",
        "arm": fov["arm"] or "",
        "embryo": fov["embryo"] or "",
        "position": fov["position"] or "",
        "path": str(tiff_path),
        "axes": header["axes"] or "",
        "shape": _format_shape(header["shape"]),
        "dtype": header["dtype"] or "",
        "n_channels": header["n_channels"] if header["n_channels"] is not None else "",
        "channel_names": "|".join(channel_names),
        "bf_channel_index": "" if roles["bf_index"] is None else roles["bf_index"],
        "gfp_channel_index": "" if roles["gfp_index"] is None else roles["gfp_index"],
        # The three geometry columns are filled by finalize_geometry(), after
        # the cross-FOV backfill has had a chance to run.
        "pixel_size_um": "",
        "z_step_um": "",
        "time_interval_s": "",
        "exposure_ms_per_channel": _format_exposure(metadata["exposure_ms_per_channel"]),
        "binning": metadata["binning"] or "",
        "objective": metadata["objective"] or "",
        "warnings": warnings,  # joined at write time
    }
    row["_roles_confident"] = roles["confident"]
    row["_ambiguity"] = roles["ambiguity"]
    row["_geometry"] = geometry
    return row


def resolve_geometry(
    header: dict[str, Any], metadata: dict[str, Any], axes: str, warnings: list[str]
) -> dict[str, float | None]:
    """Resolve pixel size, z step and time interval for one FOV.

    The OME-XML wins. The Micro-Manager sidecar is the first fallback, which is
    what the second and later positions of a multi-file OME series need: only the
    first file of such a series carries a complete Pixels element, so a later
    position arrives with no geometry at all.

    A z step or a time interval is only meaningful when the file has that axis.
    Micro-Manager writes `Interval_ms` -- and copies it into the OME-XML as
    `TimeIncrement` -- even for a single-timepoint z-stack, so a value that
    contradicts the axis layout is dropped rather than reported. Keeping it would
    invent a timelapse that was never acquired, and would report it on only the
    FOVs whose OME-XML happens to be complete.
    """
    geometry: dict[str, float | None] = {
        "pixel_size_um": header["pixel_size_um"],
        "z_step_um": header["z_step_um"],
        "time_interval_s": header["time_interval_s"],
    }
    # Each field, and the axis that has to exist for it to mean anything.
    required_axis = {"pixel_size_um": None, "z_step_um": "Z", "time_interval_s": "T"}

    for field, axis in required_axis.items():
        if axis is None or axis in axes or geometry[field] is None:
            continue
        warnings.append(
            f"{field}={geometry[field]:g} reported but the file has no {axis} axis; left empty"
        )
        geometry[field] = None

    found = metadata.get("found_keys", {})
    for field, axis in required_axis.items():
        if geometry[field] is not None or (axis is not None and axis not in axes):
            continue
        fallback = metadata.get(field)
        if fallback is None:
            continue
        geometry[field] = fallback
        warnings.append(
            f"{field} backfilled from the Micro-Manager metadata "
            f"({found.get(field, 'sidecar')}), not the OME-XML"
        )
    return geometry


def backfill_geometry_across_fovs(rows: list[dict[str, Any]]) -> None:
    """Borrow still-missing geometry from another FOV in the same folder.

    One folder is one acquisition, so sibling stage positions share the pixel
    size and the z step. This runs after the sidecar fallback and only fills
    what is still empty.
    """
    by_folder: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_folder.setdefault(str(Path(row["path"]).parent), []).append(row)

    for group in by_folder.values():
        for field in ("pixel_size_um", "z_step_um", "time_interval_s"):
            donors = [row for row in group if row["_geometry"][field] is not None]
            if not donors:
                continue
            values = {row["_geometry"][field] for row in donors}
            for row in group:
                if row["_geometry"][field] is not None:
                    continue
                if field == "z_step_um" and "Z" not in row["axes"]:
                    continue
                if field == "time_interval_s" and "T" not in row["axes"]:
                    continue
                if len(values) > 1:
                    row["warnings"].append(
                        f"{field} missing and sibling FOVs disagree ({sorted(values)}); left empty"
                    )
                    continue
                row["_geometry"][field] = donors[0]["_geometry"][field]
                row["warnings"].append(
                    f"{field} backfilled from sibling FOV {donors[0]['position']} in the same folder"
                )


def finalize_geometry(rows: list[dict[str, Any]]) -> list[str]:
    """Check calibration plausibility, then write the geometry columns.

    Returns the lines of a calibration notice, if any FOV looks wrong.
    """
    flagged: list[dict[str, Any]] = []
    for row in rows:
        geometry = row["_geometry"]
        message = check_calibration_plausibility(geometry["pixel_size_um"], geometry["z_step_um"])
        if message:
            row["warnings"].append(message)
            flagged.append(row)
        row["pixel_size_um"] = _format_number(geometry["pixel_size_um"])
        row["z_step_um"] = _format_number(geometry["z_step_um"])
        row["time_interval_s"] = _format_number(geometry["time_interval_s"])

    if not flagged:
        return []
    lines = [
        "",
        "-" * 78,
        f"CALIBRATION NOTICE: {len(flagged)} of {len(rows)} FOV(s) report an implausible pixel size",
        "-" * 78,
    ]
    for row in flagged:
        label = f"{row['arm']}/{row['embryo']}/{row['position']}"
        lines.append(
            f"  {label:<34} pixel_size_um={row['pixel_size_um']} z_step_um={row['z_step_um']}"
        )
    lines += [
        "",
        "  A z step this much larger than the lateral pixel size pairs a low-magnification",
        "  overview stack with a high-magnification lateral calibration. Micro-Manager",
        "  copies whatever the pixel-size preset last held, so treat pixel_size_um as",
        "  unverified. Resolve it against the image before drawing any scale bar.",
        "-" * 78,
    ]
    return lines


def check_exposure_binning_gate(rows: list[dict[str, Any]]) -> list[str]:
    """Gate 1: exposure or binning differing across arms voids intensity work.

    Appends a marker to the `warnings` list of every affected row and returns
    the lines to print.
    """
    by_arm: dict[str, dict[str, set[str]]] = {}
    for row in rows:
        arm = row["arm"] or "UNKNOWN_ARM"
        entry = by_arm.setdefault(arm, {"exposure": set(), "binning": set()})
        if row["exposure_ms_per_channel"]:
            entry["exposure"].add(row["exposure_ms_per_channel"])
        if row["binning"]:
            entry["binning"].add(row["binning"])

    messages: list[str] = []
    fired = False
    for field, label in (("exposure", "exposure_ms_per_channel"), ("binning", "binning")):
        arms_with_values = {arm: values for arm, values in by_arm.items() if values[field]}
        distinct: set[str] = set()
        for values in arms_with_values.values():
            distinct |= values[field]

        # Within one arm, two different settings are also a problem worth naming.
        for arm, values in arms_with_values.items():
            if len(values[field]) > 1:
                messages.append(f"  arm {arm!r} is internally inconsistent: {label} = {sorted(values[field])}")

        if len(arms_with_values) >= 2 and len(distinct) > 1:
            fired = True
            messages.append(f"  {label} differs across arms:")
            for arm in sorted(arms_with_values):
                messages.append(f"    {arm:<12} {label} = {' , '.join(sorted(arms_with_values[arm][field]))}")

        missing = [arm for arm, values in by_arm.items() if not values[field]]
        if missing:
            messages.append(f"  {label} unknown for arm(s): {sorted(missing)} (cannot be compared)")

    if fired:
        header = [
            "",
            "=" * 78,
            "GATE 1 FIRED: exposure / binning mismatch across arms",
            "=" * 78,
        ]
        footer = [
            "",
            "  The tbxta and randomseed arms were acquired at different exposure or",
            "  binning. Any cross-embryo intensity comparison is void. Do not compare",
            "  GFP intensity between arms from this acquisition; either re-acquire the",
            "  arms with matched settings, or restrict the analysis to within-arm",
            "  comparisons and ratio metrics that do not depend on absolute intensity.",
            "=" * 78,
        ]
        for row in rows:
            row["warnings"].append(GATE_EXPOSURE)
        return header + messages + footer

    if messages:
        return ["", "Exposure / binning notes (gate did not fire):"] + messages
    return []


def check_channel_role_gate(rows: list[dict[str, Any]]) -> list[str]:
    """Gate 2: unresolved brightfield / GFP roles stop downstream analysis."""
    unresolved = [row for row in rows if not row["_roles_confident"]]
    if not unresolved:
        return []

    lines = [
        "",
        "=" * 78,
        f"GATE 2 FIRED: channel roles unresolved for {len(unresolved)} of {len(rows)} FOV(s)",
        "=" * 78,
    ]
    for row in unresolved:
        label = f"{row['arm']}/{row['embryo']}/{row['position']}"
        lines.append(f"  {label:<34} channel_names = {row['channel_names'] or '(none)'}")
        lines.append(f"  {'':<34} reason        = {row['_ambiguity']}")
        row["warnings"].append(GATE_ROLES)
    lines += [
        "",
        "  Resolve the channel identity manually before running any downstream stage.",
        "  Check the acquisition settings, DisplaySettings.json, or the microscope log,",
        "  then record the correct brightfield and GFP indices. This script will not",
        "  guess from channel order: a wrong GFP assignment silently corrupts every",
        "  downstream number and is invisible in the resulting plots.",
        "=" * 78,
    ]
    return lines


def print_summary(rows: list[dict[str, Any]], out_path: Path) -> None:
    """Print the operator-facing summary table."""
    print()
    print(f"Manifest: {out_path}")
    print(f"FOVs: {len(rows)}")
    print()
    columns = [
        ("arm", 12),
        ("embryo", 8),
        ("position", 8),
        ("axes", 6),
        ("shape", 18),
        ("dtype", 8),
        ("channel_names", 22),
        ("bf", 3),
        ("gfp", 3),
        ("exposure_ms_per_channel", 24),
        ("binning", 7),
        ("pixel_size_um", 13),
        ("z_step_um", 9),
    ]
    print("  ".join(name.ljust(width) for name, width in columns))
    print("  ".join("-" * width for _, width in columns))
    for row in rows:
        values = {
            "bf": row["bf_channel_index"],
            "gfp": row["gfp_channel_index"],
        }
        cells = []
        for name, width in columns:
            text = str(values.get(name, row.get(name, "")))
            if text == "":
                text = "?"
            if len(text) > width:
                text = text[: width - 1] + "…"
            cells.append(text.ljust(width))
        print("  ".join(cells))

    print()
    grouped: dict[str, list[str]] = {}
    for row in rows:
        grouped.setdefault(row["arm"] or "UNKNOWN_ARM", []).append(f"{row['embryo']}/{row['position']}")
    for arm in sorted(grouped):
        print(f"  arm {arm!r}: {len(grouped[arm])} FOV(s) -> {', '.join(grouped[arm])}")

    per_fov_warnings = [(row, row["warnings"]) for row in rows if row["warnings"]]
    print()
    if per_fov_warnings:
        print(f"Warnings on {len(per_fov_warnings)} of {len(rows)} FOV(s):")
        for row, warnings in per_fov_warnings:
            label = f"{row['arm']}/{row['embryo']}/{row['position']}"
            for warning in warnings:
                print(f"  {label:<34} {warning}")
    else:
        print("No warnings.")


def write_manifest(rows: list[dict[str, Any]], out_path: Path) -> None:
    """Write the manifest CSV, joining the warnings list with `;`."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            record = dict(row)
            record["warnings"] = "; ".join(row["warnings"])
            writer.writerow(record)
    logger.info("wrote %d row(s) to %s", len(rows), out_path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--raw-root",
        default=DEFAULT_RAW_ROOT,
        help=f"root of the raw acquisition tree (default: {DEFAULT_RAW_ROOT})",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="manifest CSV path (default: <raw-root>/../manifest.csv)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="logging verbosity (default: INFO)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    raw_root = Path(args.raw_root)
    out_path = Path(args.out) if args.out else raw_root.parent / "manifest.csv"

    try:
        fovs = discover_fovs(raw_root)
    except FileNotFoundError as exc:
        logger.error("%s", exc)
        return 1

    if not fovs:
        logger.error("no *.ome.tif files found under %s", raw_root)
        return 1

    rows: list[dict[str, Any]] = []
    failures: list[tuple[Path, str]] = []
    for fov in fovs:
        logger.info("probing %s", fov["path"].name)
        try:
            rows.append(build_row(fov))
        except (OSError, ValueError) as exc:
            logger.error("cannot read %s: %s", fov["path"], exc)
            failures.append((fov["path"], str(exc)))

    if not rows:
        logger.error("no readable OME-TIFF among %d discovered file(s)", len(fovs))
        return 1

    backfill_geometry_across_fovs(rows)
    notice_lines = finalize_geometry(rows)
    gate_lines = check_exposure_binning_gate(rows) + check_channel_role_gate(rows)

    write_manifest(rows, out_path)
    print_summary(rows, out_path)
    for line in notice_lines + gate_lines:
        print(line)

    if failures:
        print()
        print("=" * 78)
        print(f"ERROR: {len(failures)} file(s) could not be read")
        print("=" * 78)
        for path, message in failures:
            print(f"  {path}: {message}")
        print("The manifest above covers the readable files only.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
