#!/usr/bin/env python3
"""Stage 9 -- background-subtracted panels and BF/FP composites from a Leica .lif.

What this adds over stage 7
---------------------------
`07_render_lif.py` writes one transmitted-light locator and one fluorescence panel per
series. It does not remove the illumination gradient and it does not overlay the two
channels. On the 2026-08-10 notochord batch that gradient consumed most of the visible
dynamic range -- measured on one series, real signal spanned about 800 counts while the
smooth background varied by 571 counts across the frame -- so auto-contrast stretched the
gradient rather than the specimen. This stage estimates the background with a heavy
Gaussian, subtracts it, and writes a greyscale-plus-green composite.

DISPLAY ONLY
------------
`FP_bgsub` and `COMPOSITE` have most of the absolute signal removed. They carry contrast,
not level. Do not measure them, and do not read a brightness off them. Stage 8
(`08_specificity.py`) is the only place a ratio comes from.

Do not compare brightness between two panels from this stage. Each series is
background-subtracted independently and stretched on its own percentiles, and series
differ in magnification -- photons per pixel scale roughly with the inverse square. For a
comparison, use the `__shared` panels from stage 7, and only within one magnification
group.

The frame edge keeps its gradient
---------------------------------
A Gaussian cannot see past the edge of the frame, so the background estimate degrades
within roughly two sigma of every border and that band keeps gradient residual. On a
synthetic ramp the whole-frame residual is 19.8% of the original spread while the interior
residual is 1.3%; at the default sigma of 64 px that band is about 128 px wide, some 6% of
a 2048 px frame on each side. Read the outermost band of any `FP_bgsub` or `COMPOSITE`
panel as uncorrected. The self-test measures the interior figure for this reason.

This stage does not crop
------------------------
It writes whole frames. A cropping step was written and then removed, because it did not
work and failed quietly. The box came from thresholding brightfield deviation-from-
background unioned with bright fluorescence, then taking the extent of the selected
pixels. On all three series tried -- `c02-mounted-8x`, `c02-1`, `c03-1` -- every threshold
tested returned the entire frame: a percentile cut at 97%, and robust cuts at 5, 10 and 20
scaled MADs above the median. Scattered outlier pixels reach every edge row and column, so
a min/max extent over a disconnected mask is pinned to the frame regardless of where the
specimen is. Fixing it needs a connected-component or largest-blob step, and scikit-image
is not available in the environment this stage runs in. A crop that always returns the
full frame while writing files labelled `crop` is worse than no crop, so there is none.

The August 2026 panels referred to below were cropped, by a recipe that was not recovered.

Provenance
----------
An earlier ad hoc script produced a set of these panels in August 2026 and was never
saved. This stage is a reimplementation from that set's written recipe. The background
sigma and the display percentiles here are this script's defaults, not recovered values,
so panels from this stage and panels from that August set are not comparable on
brightness. Both facts are written into the output index.

Usage
-----
    python 09_render_clean.py --lif <file.lif> --out <dir> --construct <slug> \
        --series c03-1 c03-2 c03-3 c03-4

    python 09_render_clean.py --selftest

Requires readlif, numpy, scipy and Pillow. It does not need tifffile or scikit-image, so
it runs in the gReLu environment without the extra imaging stack.
"""

from __future__ import annotations

import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

# Defaults. These are this script's choices, not values recovered from the August panels.
BG_SIGMA_PX = 64.0
FP_PCT = (1.0, 99.8)
BF_PCT = (0.5, 99.5)
# Leica LUT names, in channel order, for a transmitted-light + GFP acquisition.
LUT_BF, LUT_FP = "Gray", "Green"


def _load_readlif():
    try:
        from readlif.reader import LifFile
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise SystemExit(
            "readlif is required. On this cluster it lives outside the gReLu env:\n"
            "  export PYTHONPATH=<path-to>/agenticCRE-validation-pylibs:${PYTHONPATH:-}"
        ) from exc
    return LifFile


def channel_roles(xml_root: ET.Element, series_name: str) -> tuple[int, int]:
    """Return (bf_index, fp_index) from the Leica LUT names in the LIF XML.

    Read, never inferred from pixel statistics. An earlier version of this function
    guessed the roles from how flat each channel looked and got the c03 series backwards:
    a dark-background fluorescence frame is as flat as a transmitted-light frame, because
    in both cases most pixels sit near the frame median. The statistic does not separate
    the two, so the recorded names are the only honest source.
    """
    for element in xml_root.iter("Element"):
        if element.get("Name") != series_name:
            continue
        luts = [c.get("LUTName") for c in element.findall(".//ChannelDescription")]
        if luts == [LUT_BF, LUT_FP]:
            return 0, 1
        if luts == [LUT_FP, LUT_BF]:
            return 1, 0
        raise SystemExit(
            f"{series_name!r}: expected channel LUTs {[LUT_BF, LUT_FP]} in either order, "
            f"got {luts!r}. Refusing to guess which channel is fluorescence."
        )
    raise SystemExit(f"{series_name!r}: no matching Element in the LIF XML")


def frame(image, channel: int) -> np.ndarray:
    return np.asarray(image.get_frame(z=0, t=0, c=channel, m=0), dtype=np.float32)


def stretch(data: np.ndarray, pct: tuple[float, float]) -> tuple[np.ndarray, float, float]:
    """Map `data` onto 0..1 between two percentiles. Stays finite on a constant frame."""
    lo, hi = (float(v) for v in np.percentile(data, pct))
    if hi <= lo:
        hi = lo + 1.0
    return np.clip((data - lo) / (hi - lo), 0.0, 1.0), lo, hi


def subtract_background(fp: np.ndarray, bg_sigma: float) -> np.ndarray:
    return np.clip(fp - gaussian_filter(fp, bg_sigma), 0.0, None)


def green(channel: np.ndarray) -> np.ndarray:
    zero = np.zeros_like(channel)
    return np.dstack([zero, channel, zero])


def composite(bf: np.ndarray, fp: np.ndarray) -> np.ndarray:
    """Greyscale brightfield with green fluorescence added on top."""
    return np.dstack([bf, np.clip(bf + fp, 0.0, 1.0), bf])


def save_png(rgb: np.ndarray, path: Path) -> None:
    Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255).astype(np.uint8)).save(path)


def render(args: argparse.Namespace) -> int:
    lif_file_cls = _load_readlif()
    lif = lif_file_cls(str(args.lif))
    by_name = {image.name: image for image in lif.get_iter_image()}

    missing = [s for s in args.series if s not in by_name]
    if missing:
        raise SystemExit(
            f"series not in {args.lif.name}: {missing}\navailable: {sorted(by_name)}"
        )

    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in args.series:
        image = by_name[name]
        bf_index, fp_index = channel_roles(lif.xml_root, name)
        bf_raw = frame(image, bf_index)
        fp_raw = frame(image, fp_index)

        pixel_um = 1.0 / image.scale[0]      # readlif scale is pixels per micron
        magnification = 6.5 / pixel_um       # same convention as stage 7
        fp_bgsub = subtract_background(fp_raw, args.bg_sigma)

        bf_display, bf_lo, bf_hi = stretch(bf_raw, args.bf_pct)
        fp_raw_display, _, _ = stretch(fp_raw, args.fp_pct)
        fp_sub_display, fp_lo, fp_hi = stretch(fp_bgsub, args.fp_pct)

        stem = f"{args.construct}__{name}__mag{magnification:.2f}x"
        save_png(np.dstack([bf_display] * 3), args.out / f"{stem}__BF.png")
        save_png(green(fp_raw_display), args.out / f"{stem}__FP_raw.png")
        save_png(green(fp_sub_display), args.out / f"{stem}__FP_bgsub.png")
        save_png(composite(bf_display, fp_sub_display), args.out / f"{stem}__COMPOSITE.png")

        rows.append({
            "construct": args.construct,
            "series": name,
            "magnification": f"{magnification:.3f}",
            "pixel_size_um": f"{pixel_um:.4f}",
            "width": int(bf_display.shape[1]),
            "height": int(bf_display.shape[0]),
            "cropped": False,
            "bg_sigma_px": args.bg_sigma,
            "fp_bgsub_display_range": f"{fp_lo:.0f}-{fp_hi:.0f}",
            "bf_display_range": f"{bf_lo:.0f}-{bf_hi:.0f}",
            "note": "DISPLAY ONLY; not comparable to the August 2026 clean panels",
        })
        print(f"  {name}: {pixel_um:.3f} um/px, {magnification:.2f}x, "
              f"{bf_display.shape[1]}x{bf_display.shape[0]}")

    index = args.out / "clean_index.csv"
    with index.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nwrote {len(rows) * 4} panels and {index.name} to {args.out}")
    return 0


# --------------------------------------------------------------------------
# Self-tests. Several are mutation tests: they drive a function with input it
# must refuse, and fail if it returns a value instead.
# --------------------------------------------------------------------------

def _xml(luts: list[str], name: str = "s1") -> ET.Element:
    root = ET.Element("Root")
    element = ET.SubElement(root, "Element", {"Name": name})
    for lut in luts:
        ET.SubElement(element, "ChannelDescription", {"LUTName": lut})
    return root


def selftest() -> int:
    failures = []

    if channel_roles(_xml([LUT_BF, LUT_FP]), "s1") != (0, 1):
        failures.append("Gray,Green must map to bf=0 fp=1")
    if channel_roles(_xml([LUT_FP, LUT_BF]), "s1") != (1, 0):
        failures.append("Green,Gray must map to bf=1 fp=0")

    # An ambiguous, single-channel or unknown-LUT series must be refused, not guessed.
    # This is the check that would have caught the flatness-heuristic bug.
    for luts in (["Gray"], ["Green"], ["Red", "Green"], ["Gray", "Gray"], []):
        try:
            channel_roles(_xml(luts), "s1")
        except SystemExit:
            pass
        else:
            failures.append(f"LUTs {luts!r} should have been refused")

    try:
        channel_roles(_xml([LUT_BF, LUT_FP], name="other"), "s1")
    except SystemExit:
        pass
    else:
        failures.append("an absent series name should have been refused")

    # A constant frame must not divide by zero and must stay in range.
    flat, lo, hi = stretch(np.full((8, 8), 7.0, dtype=np.float32), FP_PCT)
    if not np.all(np.isfinite(flat)) or hi <= lo or flat.min() < 0.0 or flat.max() > 1.0:
        failures.append("stretch must stay finite and in 0..1 on a constant frame")

    # The two checks below both build arrays from BG_SIGMA_PX, so the sigma is validated
    # once and they are skipped when it is out of range. The bound is [1, 112] px on a
    # 512 px test frame: it keeps a two-sigma border from consuming the frame and leaving
    # an empty interior slice, it rejects a sub-pixel scale that rounds that border to
    # zero, and it rejects a non-finite value that would raise inside int() or
    # gaussian_filter. Each of those three was a live crash at one input, where a verdict
    # belongs.
    side, min_interior, min_sigma = 512, 64, 1.0
    max_sigma = (side - min_interior) / 4.0
    sigma_ok = np.isfinite(BG_SIGMA_PX) and min_sigma <= BG_SIGMA_PX <= max_sigma
    if not sigma_ok:
        failures.append(
            f"BG_SIGMA_PX {BG_SIGMA_PX} is outside [{min_sigma:.0f}, {max_sigma:.0f}]"
        )

    # Removing a pure gradient is the whole job, so the residual must be a small fraction
    # of the original spread -- measured on the interior, outside a two-sigma border. A
    # Gaussian cannot see past the frame edge, so that outer band keeps residual however
    # good the estimate is: on this ramp the whole-frame figure is 19.8% and the interior
    # figure is 1.3%, and only the second is a statement about the method.
    if sigma_ok:
        border = int(2 * BG_SIGMA_PX)
        yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
        gradient = 1000.0 + 4.0 * (yy + xx)
        interior = subtract_background(gradient, BG_SIGMA_PX)[border:-border, border:-border]
        if interior.ptp() > 0.02 * gradient.ptp():
            failures.append(
                f"background subtraction left {interior.ptp():.0f} of "
                f"{gradient.ptp():.0f} counts of a pure gradient in the frame interior"
            )

    # The gradient check constrains the sigma from one side only, and weakly: a sigma far
    # too small tracks a gradient even more closely, so it passes too. At BG_SIGMA_PX = 1
    # the gradient check is still green, which makes it little evidence on its own. This
    # check bounds the sigma from the other side, by requiring a specimen-scale feature to
    # SURVIVE the subtraction. Modelled as a Gaussian blob of sigma 20 px, well under the
    # 64 px default. Surviving peak as a fraction of the blob, measured: 0.2% at sigma 1,
    # 3.8% at 4, 39.0% at 16, 71.9% at 32, 91.1% at the default 64. The 75% floor passes
    # the default and fails every sigma at or below 32, separating a working setting from
    # one that eats the fish.
    if sigma_ok:
        scale_px, field, amplitude = 20.0, 100.0, 4900.0
        yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
        centre = side / 2
        blob = field + amplitude * np.exp(
            -((yy - centre) ** 2 + (xx - centre) ** 2) / (2 * scale_px ** 2)
        )
        surviving = subtract_background(blob, BG_SIGMA_PX).max()
        if surviving < 0.75 * amplitude:
            failures.append(
                f"background subtraction left only {surviving / amplitude * 100:.1f}% of a "
                f"{scale_px:.0f} px specimen-scale feature; sigma is too small"
            )

    # The composite must leave fluorescence visible in green and not tint it.
    comp = composite(np.zeros((4, 4)), np.ones((4, 4)))
    if comp[..., 1].min() < 1.0 or comp[..., 0].max() > 0.0 or comp[..., 2].max() > 0.0:
        failures.append("composite must put fluorescence in green only")

    for line in failures:
        print(f"FAIL {line}")
    print(f"{'FAIL' if failures else 'PASS'}: {len(failures)} failure(s)")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--lif", type=Path,
                        help="Leica .lif to read (no default: paths are not hardcoded)")
    parser.add_argument("--out", type=Path, help="output directory for the panels")
    parser.add_argument("--construct", help="construct slug used as the filename prefix")
    parser.add_argument("--series", nargs="+", default=[],
                        help="series names inside the .lif")
    parser.add_argument("--bg-sigma", type=float, default=BG_SIGMA_PX,
                        help=f"Gaussian sigma in pixels for the background (default {BG_SIGMA_PX})")
    parser.add_argument("--fp-pct", type=float, nargs=2, default=FP_PCT, metavar=("LO", "HI"),
                        help=f"fluorescence display percentiles (default {FP_PCT[0]} {FP_PCT[1]})")
    parser.add_argument("--bf-pct", type=float, nargs=2, default=BF_PCT, metavar=("LO", "HI"),
                        help=f"brightfield display percentiles (default {BF_PCT[0]} {BF_PCT[1]})")
    parser.add_argument("--selftest", action="store_true", help="run the checks and exit")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    for required in ("lif", "out", "construct"):
        if getattr(args, required) is None:
            parser.error(f"--{required} is required unless --selftest is given")
    if not args.series:
        parser.error("--series needs at least one series name")
    args.fp_pct = tuple(args.fp_pct)
    args.bf_pct = tuple(args.bf_pct)
    return render(args)


if __name__ == "__main__":
    sys.exit(main())
