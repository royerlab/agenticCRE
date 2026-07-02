#!/usr/bin/env python3
"""Add or verify a deterministic white scale bar in PNG mockup images.

The default rectangle matches the current 1536 x 1024 zebrafish mockup convention:
155 px wide, 7 px high, bottom-right. For a lateral 24 hpf embryo, this is intended
to visually represent a plausible 200 um scale bar, not a calibrated measurement.
"""

from __future__ import annotations

import argparse
import binascii
import json
import struct
import sys
import zlib

from pathlib import Path
from typing import Any

SIG = b"\x89PNG\r\n\x1a\n"
CHANNELS_BY_TYPE = {0: 1, 2: 3, 4: 2, 6: 4}


def paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path: Path) -> tuple[int, int, int, int, list[bytearray]]:
    data = path.read_bytes()
    if not data.startswith(SIG):
        raise ValueError(f"not a PNG: {path}")

    pos = len(SIG)
    width = height = bit_depth = color_type = interlace = None
    idat: list[bytes] = []

    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length

        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
        elif ctype == b"IDAT":
            idat.append(chunk)
        elif ctype == b"IEND":
            break

    if width is None or height is None or color_type is None:
        raise ValueError(f"missing PNG header: {path}")
    if bit_depth != 8 or color_type not in CHANNELS_BY_TYPE or interlace != 0:
        raise ValueError(
            "unsupported PNG: "
            f"bit_depth={bit_depth} color_type={color_type} interlace={interlace}"
        )

    channels = CHANNELS_BY_TYPE[color_type]
    raw = zlib.decompress(b"".join(idat))
    stride = width * channels
    rows: list[bytearray] = []
    prev = bytearray(stride)
    off = 0

    for _ in range(height):
        filt = raw[off]
        off += 1
        row = bytearray(raw[off : off + stride])
        off += stride

        for i in range(stride):
            left = row[i - channels] if i >= channels else 0
            up = prev[i]
            up_left = prev[i - channels] if i >= channels else 0
            if filt == 1:
                row[i] = (row[i] + left) & 255
            elif filt == 2:
                row[i] = (row[i] + up) & 255
            elif filt == 3:
                row[i] = (row[i] + ((left + up) >> 1)) & 255
            elif filt == 4:
                row[i] = (row[i] + paeth(left, up, up_left)) & 255
            elif filt != 0:
                raise ValueError(f"unknown PNG filter {filt}")

        rows.append(row)
        prev = row

    return width, height, color_type, channels, rows


def write_png(
    path: Path,
    width: int,
    height: int,
    color_type: int,
    rows: list[bytearray],
) -> None:
    channels = CHANNELS_BY_TYPE[color_type]

    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + ctype
            + payload
            + struct.pack(">I", binascii.crc32(ctype + payload) & 0xFFFFFFFF)
        )

    raw = bytearray()
    for row in rows:
        if len(row) != width * channels:
            raise ValueError("row width mismatch")
        raw.append(0)
        raw.extend(row)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    output = (
        SIG
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(output)


def bar_rect(width: int, height: int, args: argparse.Namespace) -> tuple[int, int, int, int]:
    bar_w = max(args.min_width, round(width * args.width_fraction))
    bar_h = max(args.min_height, round(height * args.height_fraction))
    margin_right = round(width * args.margin_right_fraction)
    margin_bottom = round(height * args.margin_bottom_fraction)
    x0 = width - margin_right - bar_w
    y0 = height - margin_bottom - bar_h
    return max(0, x0), max(0, y0), min(width, x0 + bar_w), min(height, y0 + bar_h)


def pixel_is_white(
    row: bytearray,
    x: int,
    color_type: int,
    channels: int,
    threshold: int,
) -> bool:
    idx = x * channels
    if color_type == 0:
        return row[idx] >= threshold
    if color_type == 4:
        return row[idx] >= threshold and row[idx + 1] >= threshold
    if color_type == 2:
        return all(value >= threshold for value in row[idx : idx + 3])
    return (
        all(value >= threshold for value in row[idx : idx + 3])
        and row[idx + 3] >= threshold
    )


def draw_white_bar(
    rows: list[bytearray],
    color_type: int,
    channels: int,
    rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = rect
    for y in range(y0, y1):
        row = rows[y]
        for x in range(x0, x1):
            idx = x * channels
            if color_type == 0:
                row[idx] = 255
            elif color_type == 4:
                row[idx] = 255
                row[idx + 1] = 255
            elif color_type == 2:
                row[idx : idx + 3] = b"\xff\xff\xff"
            else:
                row[idx : idx + 4] = b"\xff\xff\xff\xff"


def add_bar(args: argparse.Namespace) -> int:
    src = Path(args.input)
    dst = Path(args.output)
    width, height, color_type, channels, rows = read_png(src)
    rect = bar_rect(width, height, args)
    draw_white_bar(rows, color_type, channels, rect)
    write_png(dst, width, height, color_type, rows)
    print(
        json.dumps(
            {
                "ok": True,
                "input": str(src),
                "output": str(dst),
                "size": [width, height],
                "rect": list(rect),
            }
        )
    )
    return 0


def check_bar(args: argparse.Namespace) -> int:
    path = Path(args.input)
    width, height, color_type, channels, rows = read_png(path)
    x0, y0, x1, y1 = bar_rect(width, height, args)
    total = max(1, (x1 - x0) * (y1 - y0))
    white = 0

    for y in range(y0, y1):
        row = rows[y]
        for x in range(x0, x1):
            if pixel_is_white(row, x, color_type, channels, args.threshold):
                white += 1

    coverage = white / total
    result: dict[str, Any] = {
        "ok": coverage >= args.min_coverage,
        "input": str(path),
        "size": [width, height],
        "rect": [x0, y0, x1, y1],
        "white_coverage": round(coverage, 4),
    }
    print(json.dumps(result))
    return 0 if result["ok"] else 1


def add_geometry_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--width-fraction", type=float, default=0.101)
    parser.add_argument("--height-fraction", type=float, default=0.0068)
    parser.add_argument("--margin-right-fraction", type=float, default=0.022)
    parser.add_argument("--margin-bottom-fraction", type=float, default=0.047)
    parser.add_argument("--min-width", type=int, default=120)
    parser.add_argument("--min-height", type=int, default=6)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="write a PNG copy with a white scale bar")
    add_parser.add_argument("input")
    add_parser.add_argument("output")
    add_geometry_args(add_parser)
    add_parser.set_defaults(func=add_bar)

    check_parser = subparsers.add_parser(
        "check",
        help="verify the expected scale-bar rectangle",
    )
    check_parser.add_argument("input")
    add_geometry_args(check_parser)
    check_parser.add_argument("--threshold", type=int, default=245)
    check_parser.add_argument("--min-coverage", type=float, default=0.98)
    check_parser.set_defaults(func=check_bar)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
