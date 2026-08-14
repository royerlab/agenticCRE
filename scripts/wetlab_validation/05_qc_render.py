#!/usr/bin/env python3
"""Stage 5: render paired brightfield / GFP QC contact sheets in the oriented frame.

One PNG per field of view, four panels: brightfield and GFP, each as a maximum
intensity projection over all z planes and over a matched plane count.

Shared display range, and why it is not optional
-----------------------------------------------
The GFP range is computed once across every FOV in the run and applied
unchanged to every panel. `tbxta` is the positive control, a known notochord
driver; `randomseed` is the design under test. There is no negative control in
this batch, so no measured GFP floor exists. Autoscaling each panel to its own
percentiles would divide each image by its own brightness and pull the design
arm's apparent signal toward the control's, manufacturing an agreement that is
not in the data. The script prints the range it used and asserts it is
identical across FOVs. Brightfield gets its own shared range on the same logic.

The range comes from percentiles pooled over all FOVs, not from the extremes.
Every FOV here has GFP pixels at 65507 out of a 16-bit ceiling of 65535, so the
maximum is saturated and using it would compress every panel into the noise.

Matched plane count, and why both projections ship
--------------------------------------------------
The arms were acquired to different depths: 16 planes for `randomseed` against
11 for `tbxta`, at 20 um steps, so 320 um against 220 um. A maximum intensity
projection over more planes has more chances to catch a bright voxel, which
biases any cross-arm comparison of brightness in favour of the deeper stack.
The bias cannot be removed after the fact, so it is shown instead: every sheet
carries the all-planes projection and a projection over the first N planes,
where N is the smallest plane count in the run. Both are labelled with the
number of planes they used.

`--matched-mode` selects which planes the matched projection takes: `first`
(default) takes planes 0 to N-1, `centre` takes the middle N. `first` is the
default because plane 0 is the common reference across the arms; `centre` is
available because the first plane of the randomseed stack is focused on the
dish rather than the embryo.

No scale bar
------------
`pixel_size_um` reads 0.14 in the metadata. Over 2048 x 2448 px that covers
287 x 343 um, which cannot be reconciled with a 20 um z step through a stack
that stays inside the specimen -- the probe stage flags the same inconsistency.
A scale bar drawn on a wrong calibration is worse than no scale bar, because it
looks authoritative and travels into figures. The panels print their extent in
pixels and state that the calibration is unresolved.

Usage:
    python scripts/wetlab_validation/05_qc_render.py
    python scripts/wetlab_validation/05_qc_render.py --matched-mode centre
    python scripts/wetlab_validation/05_qc_render.py --fine-rotate
    python scripts/wetlab_validation/05_qc_render.py --percentiles 1 99.5
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import logging
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # headless node, DISPLAY unset

import matplotlib.pyplot as plt
import numpy as np
import tifffile
import zarr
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

CALIBRATION_NOTE = (
    "No scale bar: pixel_size_um reads 0.14, which over this frame covers only "
    "287 x 343 um and cannot be reconciled with the 20 um z step. Lateral "
    "calibration is UNRESOLVED."
)

# Batch-level caveats, condensed for the figure. The sidecar carries the fuller
# wording under `batch_caveats`; these are what a reader of the PNG alone needs.
# The stage line is a morphological observation and is labelled as one: no
# developmental stage has been estimated and none should be read into it.
FIGURE_BATCH_CAVEATS = [
    "Stage may not be matched between arms (OBSERVATION, not a measurement): the randomseed "
    "embryo appears more developed than the tbxta pair -- more elongated, more distinct somites, "
    "a visible eye. If the arms sit at different stages then notochord size and expression timing "
    "differ, weakening cross-arm comparison on its own, separately from exposure and z-depth. "
    "No hpf has been estimated; do not infer one from this note.",
    "No negative control in this batch, so there is no measured GFP floor to anchor against.",
]


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def read_projections(
    path: Path, channel: int, matched_planes: int, matched_mode: str
) -> dict[str, Any]:
    """Return all-plane and matched-plane maximum intensity projections of one channel.

    `_multifile=False` is mandatory. Without it a multi-file OME series follows
    its sibling stage positions and the array returned is a different embryo.

    Planes are read one at a time and folded into a running maximum, so peak
    memory is two planes (~20 MB) rather than a whole 160 MB field of view.
    """
    with tifffile.TiffFile(path, _multifile=False) as handle:
        series = handle.series[0]
        axes = series.axes
        store = zarr.open(series.aszarr(), mode="r")

        if axes == "ZCYX":
            n_planes = store.shape[0]

            def plane(index: int) -> np.ndarray:
                return np.asarray(store[index, channel])

        elif axes == "CZYX":
            n_planes = store.shape[1]

            def plane(index: int) -> np.ndarray:
                return np.asarray(store[channel, index])

        elif axes == "CYX":
            n_planes = 1

            def plane(index: int) -> np.ndarray:
                return np.asarray(store[channel])

        else:
            raise ValueError(f"unsupported axis order {axes!r} in {path.name}; extend this reader")

        count = min(matched_planes, n_planes)
        if matched_mode == "centre":
            start = max(0, (n_planes - count) // 2)
        else:
            start = 0
        matched_indices = range(start, start + count)

        all_mip = None
        matched_mip = None
        for index in range(n_planes):
            current = plane(index)
            all_mip = current if all_mip is None else np.maximum(all_mip, current)
            if index in matched_indices:
                matched_mip = current if matched_mip is None else np.maximum(matched_mip, current)

    return {
        "all_mip": all_mip,
        "matched_mip": matched_mip,
        "n_planes": n_planes,
        "matched_planes": count,
        "matched_range": (matched_indices.start, matched_indices.stop - 1),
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


# --------------------------------------------------------------------------
# Display range
# --------------------------------------------------------------------------


def shared_display_range(
    images: list[np.ndarray], low: float, high: float
) -> dict[str, Any]:
    """One display range for a channel, pooled over every FOV.

    Percentiles are taken on the pooled pixels of all FOVs, so no single field
    sets the range on its own. The maximum is reported alongside for context:
    every FOV here reaches 65507, so a max-based range would be set by
    saturated pixels and would flatten the panels.
    """
    pooled = np.concatenate([image.ravel()[::7] for image in images])  # stride keeps it cheap
    vmin, vmax = (float(v) for v in np.percentile(pooled, [low, high]))
    if vmax <= vmin:
        vmax = vmin + 1.0
    # The camera tops out at 65507, not the 65535 a 16-bit type allows, so a test
    # against the type maximum reports zero saturation on a saturated image.
    near_ceiling = 65000
    saturated = int(np.count_nonzero(pooled >= near_ceiling))
    return {
        "vmin": vmin,
        "vmax": vmax,
        "percentiles": [low, high],
        "pooled_min": float(pooled.min()),
        "pooled_max": float(pooled.max()),
        "near_ceiling_threshold": near_ceiling,
        "pixels_near_ceiling": saturated,
        "fraction_near_ceiling": float(saturated / pooled.size),
        "n_fovs_pooled": len(images),
    }


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def render_sheet(
    entry: dict[str, Any],
    panels: dict[str, np.ndarray],
    ranges: dict[str, dict[str, Any]],
    metadata: dict[str, Any],
    out_dir: Path,
    fine_rotate: bool,
) -> Path:
    """Write one four-panel contact sheet.

    The sheet is built to be read at a glance by a person and by a vision
    model, so every panel states its own channel, exposure and plane count
    rather than relying on position in a grid, and the display range is printed
    on the panel that it governs. Nothing is encoded in colour alone: both
    channels render in greyscale and every distinction is carried by text.
    """
    label = f"{entry['arm']} / {entry['embryo']} / {entry['position']}"
    role = ROLE_OF_ARM.get(entry["arm"], UNKNOWN_ROLE)

    # Size the figure from the panel aspect. A rot90 turns these frames portrait,
    # and a fixed landscape figure then pads every panel with white margin, which
    # shrinks the embryo in the rendered PNG a reviewer actually looks at.
    # Size the figure from the panel aspect, then place the axes explicitly.
    #
    # A rot90 turns these frames portrait, so a fixed landscape figure pads every
    # panel with white margin and shrinks the embryo in the PNG a reviewer looks
    # at. Sizing from the aspect fixes that but breaks `tight_layout`: with a
    # three-line title on each panel it drew the second row's titles across the
    # first row's images. The bands below are an explicit inch budget converted to
    # figure fractions, which is deterministic for any aspect.
    sample = panels["bf_all"]
    aspect = sample.shape[0] / sample.shape[1]
    cell_width = 6.4
    panel_height = cell_width * aspect
    # footer_band carries the calibration note, the depth confound, the batch
    # caveats and, where the dorsal call is unconfirmed, that warning too.
    suptitle_band, title_band, footer_band = 0.95, 1.0, 1.85
    figure_height = suptitle_band + 2 * (title_band + panel_height) + footer_band

    figure, axes = plt.subplots(
        2, 2, figsize=(2 * cell_width + 1.0, figure_height), facecolor="white"
    )
    figure.subplots_adjust(
        left=0.012,
        right=0.988,
        top=1 - (suptitle_band + title_band) / figure_height,
        bottom=footer_band / figure_height,
        hspace=title_band / panel_height,
        wspace=0.04,
    )
    order = [
        ("bf_all", "BRIGHTFIELD", "brightfield", "all planes"),
        ("gfp_all", "GFP", "gfp", "all planes"),
        ("bf_matched", "BRIGHTFIELD", "brightfield", "matched plane count"),
        ("gfp_matched", "GFP", "gfp", "matched plane count"),
    ]

    for axis, (key, channel_label, range_key, projection_label) in zip(axes.ravel(), order):
        image = panels[key]
        limits = ranges[range_key]
        axis.imshow(image, cmap="gray", vmin=limits["vmin"], vmax=limits["vmax"],
                    interpolation="nearest")
        planes = (
            metadata["n_planes"]
            if projection_label == "all planes"
            else metadata["matched_planes"]
        )
        depth_um = planes * metadata["z_step_um"] if metadata["z_step_um"] else None
        depth_text = f", {depth_um:g} um" if depth_um else ""
        exposure = metadata["exposure_ms"].get(channel_label.title()) or metadata[
            "exposure_ms"
        ].get(metadata[f"{range_key}_channel_name"], None)
        exposure_text = f"{exposure:g} ms" if exposure else "exposure unknown"

        axis.set_title(
            f"{channel_label}  --  {projection_label}\n"
            f"MIP over {planes} z planes{depth_text} at {metadata['z_step_um']:g} um step  |  "
            f"{exposure_text}\n"
            f"display range {limits['vmin']:.0f} - {limits['vmax']:.0f} "
            f"(shared across all {limits['n_fovs_pooled']} FOVs)",
            fontsize=10.5,
        )
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_edgecolor("#222222")
            spine.set_linewidth(2.0)

        # Panel tag: readable without reference to the caption or grid position.
        axis.text(
            0.015, 0.985, f"{channel_label[:2]} {projection_label.split()[0]}",
            transform=axis.transAxes, fontsize=13, fontweight="bold",
            color="white", va="top", ha="left",
            bbox=dict(boxstyle="square,pad=0.35", facecolor="#111111", edgecolor="none", alpha=0.85),
        )
        axis.text(
            0.985, 0.015, f"{image.shape[1]} w x {image.shape[0]} h px",
            transform=axis.transAxes, fontsize=10, color="white", va="bottom", ha="right",
            bbox=dict(boxstyle="square,pad=0.3", facecolor="#111111", edgecolor="none", alpha=0.75),
        )

    # Orientation key, drawn once so the reader knows which way the frame points.
    # Both labels sit on a dark box: they land on embryo tissue as often as on
    # background, and coloured text alone is unreadable over the darker one.
    key_axis = axes[0, 0]
    plate = dict(boxstyle="square,pad=0.3", facecolor="#111111", edgecolor="none", alpha=0.85)
    key_axis.annotate(
        "", xy=(0.30, 0.075), xytext=(0.60, 0.075), xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>", lw=3.0, color="#3ddc5b"),
    )
    key_axis.text(0.615, 0.075, "ANTERIOR", transform=key_axis.transAxes, color="#3ddc5b",
                  fontsize=11.5, fontweight="bold", va="center", ha="left", bbox=plate)
    key_axis.annotate(
        "", xy=(0.075, 0.60), xytext=(0.075, 0.30), xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>", lw=3.0, color="#c9a0ff"),
    )
    key_axis.text(0.10, 0.45, "DORSAL", transform=key_axis.transAxes, color="#c9a0ff",
                  fontsize=11.5, fontweight="bold", va="center", ha="left", rotation=90,
                  bbox=plate)

    transform_text = (
        f"rot90_k={entry['rot90_k']} flip_lr={entry['flip_lr']} flip_ud={entry['flip_ud']}"
    )
    fine_text = (
        f"fine rotation {entry['fine_angle_deg']:+.1f} deg APPLIED (interpolated)"
        if fine_rotate
        else f"fine rotation {entry['fine_angle_deg']:+.1f} deg NOT applied (lossless)"
    )
    grades = entry.get("confidence_per_axis", {})
    grade_text = (
        f"A-P {grades.get('anterior_posterior', '?').upper()} / D-V {grades.get('dorsal_ventral', '?').upper()}"
        if grades
        else entry.get("confidence", "?").upper()
    )
    # Spell out who set the orientation. `agent_override` on its own reads like a
    # sign-off; it is an agent agreeing with its own output, which is the weakest
    # kind of evidence this pipeline produces and must not look like the strongest.
    source_text = {
        "human_override": "human override",
        "agent_override": "AGENT override -- NO HUMAN REVIEW",
        "auto": "auto proposal -- NO HUMAN REVIEW",
    }.get(entry.get("source", ""), f"{entry.get('source', '?')} -- NO HUMAN REVIEW")
    if entry.get("human_confirmed"):
        source_text = f"human override, confirmed by {entry.get('reviewed_by')}"

    # Three short lines rather than two long ones: a long suptitle is clipped at
    # the figure edge instead of wrapping.
    figure.suptitle(
        f"{label}   --   {role}\n"
        f"orientation {transform_text}, {fine_text}\n"
        f"{source_text}  |  review {entry.get('review', '?')}  |  heuristic grade {grade_text}",
        fontsize=12, fontweight="bold", y=1 - 0.1 / figure_height, va="top",
    )

    footer = []
    if grades.get("dorsal_ventral") == "low" and not entry.get("human_confirmed"):
        footer.append(
            "DORSAL SIDE UNCONFIRMED: the dorsoventral heuristic scored below its own threshold "
            "on this FOV, so which way is up rests on an agent reading somite striation and yolk "
            "position off the brightfield, not on a measurement, and no person has checked it."
        )
    footer.append(CALIBRATION_NOTE)
    footer.extend(FIGURE_BATCH_CAVEATS)
    if metadata["matched_planes"] != metadata["n_planes"]:
        footer.append(
            f"Depth confound: this FOV has {metadata['n_planes']} planes; the matched panels use "
            f"{metadata['matched_planes']} (indices {metadata['matched_range'][0]}-"
            f"{metadata['matched_range'][1]}) so the arms project equal depth. A deeper stack has "
            "more chances to catch a bright voxel, so compare arms on the matched panels."
        )
    else:
        footer.append(
            f"This FOV has the shallowest stack in the run ({metadata['n_planes']} planes), so its "
            "matched panels are identical to its all-plane panels."
        )
    if entry.get("notes"):
        footer.append("Orientation caveats: " + "; ".join(entry["notes"][:2]))
    figure.text(
        0.008, 0.1 / figure_height, "\n".join(footer),
        fontsize=8.5, color="#111111", va="bottom", wrap=True,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"qc_{entry['arm']}_{entry['embryo']}_{entry['position']}.png"
    figure.savefig(out_path, dpi=105)
    plt.close(figure)
    return out_path


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def read_manifest(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_sidecar(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("fovs", {})


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--manifest", default=None, help="default: <base>/manifest.csv")
    parser.add_argument("--sidecar", default=None, help=f"default: <base>/{SIDECAR_NAME}")
    parser.add_argument("--qc-dir", default=None, help="default: <base>/qc")
    parser.add_argument("--matched-mode", choices=["first", "centre"], default="first",
                        help="which planes the matched projection takes (default: first)")
    parser.add_argument("--percentiles", nargs=2, type=float, default=[0.5, 99.9],
                        metavar=("LOW", "HIGH"),
                        help="pooled percentiles for the shared display range (default: 0.5 99.9)")
    parser.add_argument("--fine-rotate", action="store_true",
                        help="also apply fine_angle_deg. Interpolates, so the output is no longer "
                             "the measured pixels; off by default")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)

    base = Path(args.base)
    manifest_path = Path(args.manifest) if args.manifest else base / "manifest.csv"
    sidecar_path = Path(args.sidecar) if args.sidecar else base / SIDECAR_NAME
    qc_dir = Path(args.qc_dir) if args.qc_dir else base / "qc"

    if not manifest_path.is_file():
        logger.error("no manifest at %s; run 01_probe.py first", manifest_path)
        return 1
    rows = read_manifest(manifest_path)
    if not rows:
        logger.error("manifest %s has no rows", manifest_path)
        return 1

    sidecar = load_sidecar(sidecar_path)
    if not sidecar:
        logger.warning(
            "no orientation sidecar at %s; rendering in the as-acquired frame. Run 04_orient.py "
            "to orient the embryos.", sidecar_path,
        )

    plane_counts = []
    for row in rows:
        shape = [int(n) for n in row["shape"].split("x")] if row.get("shape") else []
        axes = row.get("axes", "")
        plane_counts.append(shape[axes.index("Z")] if "Z" in axes and shape else 1)
    matched_planes = min(plane_counts)

    print()
    print("=" * 78)
    print("PLANE COUNTS AND THE MATCHED PROJECTION")
    print("=" * 78)
    for row, count in zip(rows, plane_counts):
        z_step = float(row["z_step_um"]) if row.get("z_step_um") else float("nan")
        print(f"  {row['arm']}/{row['embryo']}/{row['position']:<6} {count:2d} planes "
              f"x {z_step:g} um = {count * z_step:g} um depth")
    print(f"\n  matched plane count = {matched_planes} (the smallest), mode '{args.matched_mode}'")
    if len(set(plane_counts)) > 1:
        deepest = max(plane_counts)
        print(f"  DEPTH CONFOUND: stacks differ, {matched_planes} against {deepest} planes. A MIP over")
        print("  more planes has more chances to catch a bright voxel, which favours the deeper")
        print("  stack. Compare arms on the matched panels, not the all-plane panels.")

    # Pass 1: read every projection, so the display range sees all FOVs before
    # anything is drawn. A range computed per FOV would defeat the whole point.
    loaded: list[dict[str, Any]] = []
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

        logger.info("%s: projecting brightfield and GFP", key)
        try:
            brightfield = read_projections(Path(row["path"]), bf_index, matched_planes, args.matched_mode)
            gfp = read_projections(Path(row["path"]), gfp_index, matched_planes, args.matched_mode)
        except (OSError, ValueError) as exc:
            logger.error("%s: %s", key, exc)
            failures.append((key, str(exc)))
            continue

        exposures = parse_exposure(row.get("exposure_ms_per_channel", ""))
        loaded.append(
            {
                "key": key,
                "row": row,
                "brightfield": brightfield,
                "gfp": gfp,
                "exposures": exposures,
                "bf_channel_name": channel_names[bf_index] if bf_index < len(channel_names) else "",
                "gfp_channel_name": channel_names[gfp_index] if gfp_index < len(channel_names) else "",
            }
        )

    if not loaded:
        logger.error("no FOV could be read")
        for key, message in failures:
            logger.error("  %s: %s", key, message)
        return 1

    low, high = args.percentiles
    ranges = {
        "brightfield": shared_display_range(
            [item["brightfield"]["all_mip"] for item in loaded], low, high
        ),
        "gfp": shared_display_range([item["gfp"]["all_mip"] for item in loaded], low, high),
    }

    print()
    print("=" * 78)
    print("SHARED DISPLAY RANGE, COMPUTED ONCE ACROSS ALL FOVs")
    print("=" * 78)
    for channel, limits in ranges.items():
        print(f"  {channel:<12} vmin {limits['vmin']:9.1f}   vmax {limits['vmax']:9.1f}   "
              f"(pooled p{limits['percentiles'][0]}/p{limits['percentiles'][1]} "
              f"over {limits['n_fovs_pooled']} FOVs)")
        print(f"  {'':<12} pooled min {limits['pooled_min']:.0f}, pooled max {limits['pooled_max']:.0f}, "
              f"{limits['pixels_near_ceiling']} sampled pixels >= {limits['near_ceiling_threshold']} "
              f"({limits['fraction_near_ceiling']:.2%} saturated)")
    print()
    print("  Applied identically to every panel. Per-image autoscaling would divide each")
    print("  image by its own brightness and pull the design arm toward the positive control,")
    print("  manufacturing an agreement that is not in the data. There is no negative control")
    print("  in this batch, so there is no measured GFP floor to anchor against.")

    # Pass 2: draw.
    written: dict[str, Path] = {}
    applied: dict[str, list[tuple[float, float]]] = {"brightfield": [], "gfp": []}
    for item in loaded:
        row = item["row"]
        key = item["key"]
        entry = sidecar.get(key, {})
        transform = {
            "rot90_k": int(entry.get("rot90_k", 0)),
            "flip_lr": bool(entry.get("flip_lr", False)),
            "flip_ud": bool(entry.get("flip_ud", False)),
        }
        display_entry = dict(entry)
        display_entry.setdefault("arm", row["arm"])
        display_entry.setdefault("embryo", row["embryo"])
        display_entry.setdefault("position", row["position"])
        display_entry.setdefault("fine_angle_deg", 0.0)
        display_entry.setdefault("human_confirmed", False)
        display_entry.setdefault("reviewed_by", None)
        display_entry.update(transform)
        if not entry:
            display_entry["source"] = "no sidecar entry -- AS ACQUIRED, NOT ORIENTED"
            display_entry["review"] = "not oriented"

        panels = {}
        for name, source in (
            ("bf_all", item["brightfield"]["all_mip"]),
            ("bf_matched", item["brightfield"]["matched_mip"]),
            ("gfp_all", item["gfp"]["all_mip"]),
            ("gfp_matched", item["gfp"]["matched_mip"]),
        ):
            oriented = apply_lossless(source, **transform)
            if args.fine_rotate and display_entry.get("fine_angle_deg"):
                # Fill the corners the rotation opens up with a flat constant, not
                # with `mode="nearest"`. Edge replication smears the border pixels
                # into radial streaks that read as structure in the rendered PNG.
                # A flat block is visibly not data.
                oriented = ndi_rotate(
                    oriented,
                    display_entry["fine_angle_deg"],
                    reshape=True,
                    order=1,
                    mode="constant",
                    cval=float(np.median(oriented)),
                )
            panels[name] = oriented

        z_step = float(row["z_step_um"]) if row.get("z_step_um") else 0.0
        metadata = {
            "n_planes": item["brightfield"]["n_planes"],
            "matched_planes": item["brightfield"]["matched_planes"],
            "matched_range": item["brightfield"]["matched_range"],
            "z_step_um": z_step,
            "exposure_ms": item["exposures"],
            "brightfield_channel_name": item["bf_channel_name"],
            "gfp_channel_name": item["gfp_channel_name"],
        }
        written[key] = render_sheet(
            display_entry, panels, ranges, metadata, qc_dir, args.fine_rotate
        )
        applied["brightfield"].append((ranges["brightfield"]["vmin"], ranges["brightfield"]["vmax"]))
        applied["gfp"].append((ranges["gfp"]["vmin"], ranges["gfp"]["vmax"]))
        logger.info("%s: contact sheet -> %s", key, written[key])

    print()
    print("=" * 78)
    print("RANGE ACTUALLY APPLIED, PER FOV")
    print("=" * 78)
    header = f"  {'fov':<32} {'brightfield vmin-vmax':<26} {'gfp vmin-vmax':<26}"
    print(header)
    print("  " + "-" * (len(header) - 2))
    for key, bf_limits, gfp_limits in zip(written, applied["brightfield"], applied["gfp"]):
        print(f"  {key:<32} {bf_limits[0]:9.1f} - {bf_limits[1]:9.1f}      "
              f"{gfp_limits[0]:9.1f} - {gfp_limits[1]:9.1f}")
    identical = len(set(applied["brightfield"])) == 1 and len(set(applied["gfp"])) == 1
    print()
    print(f"  identical across all {len(written)} FOVs: {identical}")
    if not identical:
        print("  ERROR: the ranges diverged. Cross-arm brightness comparison is void.")
        return 1

    print()
    print("=" * 78)
    print("ORIENTATION PROVENANCE OF THE RENDERED FRAMES")
    print("=" * 78)
    for key in written:
        entry = sidecar.get(key, {})
        grades = entry.get("confidence_per_axis", {})
        print(f"  {key:<32} source {entry.get('source', 'none'):<16} "
              f"review {entry.get('review', 'none'):<22} "
              f"human_confirmed {bool(entry.get('human_confirmed'))}")
        if grades.get("dorsal_ventral") == "low" and not entry.get("human_confirmed"):
            print(f"  {'':<32} D-V LOW and unconfirmed: which way is up rests on an agent "
                  "reading somite striation, not a measurement")

    print()
    print("=" * 78)
    print("CONTACT SHEETS")
    print("=" * 78)
    for key, path in written.items():
        print(f"  {key:<32} {path}")
    print()
    print(f"  {CALIBRATION_NOTE}")
    for caveat in FIGURE_BATCH_CAVEATS:
        print(f"  {caveat}")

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
