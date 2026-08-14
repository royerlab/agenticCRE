#!/usr/bin/env python3
"""Shared IO helpers for the wet-lab validation imaging pipeline.

Every stage of the pipeline reads the same Micro-Manager OME-TIFF trees, so the
discovery, header-probe, metadata-parse and channel-classification logic lives
here instead of in the stage scripts.

Four public functions:

    discover_fovs(raw_root)     Walk a raw tree and return one record per FOV.
    probe_ome_tiff(path)        Read the OME-XML header of one TIFF.
    parse_mm_metadata(path)     Read the Micro-Manager `_metadata.txt` sidecar.
    classify_channels(names)    Map channel names to brightfield / GFP roles.

Two rules hold across this module.

`probe_ome_tiff` never reads pixel data. The files are 200-320 MB each and
later stages assume a probe costs a header read, not an array read. It opens
the file with `_multifile=False` so a multi-file OME series does not pull in
sibling TIFFs.

Nothing here raises on missing metadata. Micro-Manager key names drift between
versions, so each lookup tries several spellings, records which spelling
matched under `found_keys`, and appends a string to `warnings` when it finds
nothing. The caller decides what a miss means; a stage that aborts on the first
odd file cannot produce the manifest the operator needs to triage the run.

Importing this module: `import _io` does not work. `_io` is a CPython builtin,
the C accelerator behind the stdlib `io`, and builtin modules outrank every
`sys.path` entry, so the import returns the stdlib module and fails on the first
name it does not have. Adding this directory to `sys.path` does not help. Load
it by file path instead, as `01_probe.py` does in `_load_io_helpers()`:

    import importlib.util
    spec = importlib.util.spec_from_file_location("wetlab_validation_io", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
"""

from __future__ import annotations

import json
import logging
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterator

import tifffile

logger = logging.getLogger(__name__)

# Folder grammar: <YYYYMMDD>_<arm>_<embryo>_<trailing fields>
_FOLDER_RE = re.compile(
    r"^(?P<date>\d{8})_(?P<arm>[A-Za-z0-9.+-]+)_(?P<embryo>embryo\d+)(?:_(?P<rest>.*))?$"
)
# Micro-Manager stage position, e.g. the Pos0 in ..._MMStack_Pos0.ome.tif
_POSITION_RE = re.compile(r"(?P<position>Pos\d+)", re.IGNORECASE)

# Micro-Manager names each per-plane metadata block
# `FrameKey-<frame>-<channel>-<slice>`. The middle integer is the channel index,
# and on real acquisitions it is the only channel identity present: the block
# body carries neither `Channel` nor `ChannelIndex`.
_FRAMEKEY_RE = re.compile(r"^FrameKey-(?P<frame>\d+)-(?P<channel>\d+)-(?P<slice>\d+)", re.IGNORECASE)

# A z-step this many times the lateral pixel size means the lateral calibration
# is almost certainly stale. See `check_calibration_plausibility`.
_MAX_PLAUSIBLE_Z_TO_XY_RATIO = 20.0

# OME PhysicalSize*Unit -> multiplier into micrometres.
_UNIT_TO_UM = {
    "nm": 1e-3,
    "µm": 1.0,
    "um": 1.0,
    "micron": 1.0,
    "microns": 1.0,
    "micrometer": 1.0,
    "micrometre": 1.0,
    "mm": 1e3,
    "cm": 1e4,
    "m": 1e6,
}
# OME TimeIncrementUnit -> multiplier into seconds.
_UNIT_TO_S = {"ms": 1e-3, "s": 1.0, "sec": 1.0, "second": 1.0, "min": 60.0, "h": 3600.0}

# Channel-name evidence for each role. Long, unambiguous fragments match as
# substrings; short tokens that could sit inside an unrelated word ("bf", "tl",
# "dic", "488") must match as a whole token.
_ROLE_SUBSTRINGS: dict[str, tuple[str, ...]] = {
    "brightfield": ("brightfield", "bright", "phase", "transmitted", "trans", "label-free", "labelfree"),
    "gfp": ("gfp", "egfp", "sfgfp", "fitc", "green", "mneongreen", "neongreen", "staygold"),
}
_ROLE_TOKENS: dict[str, tuple[str, ...]] = {
    "brightfield": ("bf", "dic", "tl", "white"),
    "gfp": ("gfp", "fitc", "488"),
}
# Names that carry no role information at all. Micro-Manager writes these when
# the acquisition used an unnamed preset.
_UNINFORMATIVE_RE = re.compile(
    r"^(default|channel[\s_-]*\d*|ch[\s_-]*\d*|c\d*|\d+|none|unknown|)$", re.IGNORECASE
)


# --------------------------------------------------------------------------
# FOV discovery
# --------------------------------------------------------------------------


def _parse_name_fields(text: str) -> dict[str, str | None]:
    """Pull date / arm / embryo out of a folder or file name."""
    match = _FOLDER_RE.match(text)
    if match is None:
        return {"date": None, "arm": None, "embryo": None}
    return {
        "date": match.group("date"),
        "arm": match.group("arm"),
        "embryo": match.group("embryo"),
    }


def _find_metadata_sidecar(tiff_path: Path, position: str | None) -> tuple[Path | None, str | None]:
    """Locate the `_metadata.txt` that belongs to one OME-TIFF.

    Returns the path and, when the exact sibling is absent, a warning string.
    """
    # Micro-Manager names the sidecar after the TIFF: X_Pos0.ome.tif -> X_Pos0_metadata.txt
    base = tiff_path.name
    for suffix in (".ome.tif", ".ome.tiff", ".tif", ".tiff"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    exact = tiff_path.parent / f"{base}_metadata.txt"
    if exact.is_file():
        return exact, None

    candidates = sorted(tiff_path.parent.glob("*_metadata.txt"))
    if position:
        matched = [p for p in candidates if position.lower() in p.name.lower()]
        if len(matched) == 1:
            return matched[0], f"metadata sidecar matched by position, not exact name: {matched[0].name}"
    if len(candidates) == 1:
        return candidates[0], f"metadata sidecar guessed as the only one in the folder: {candidates[0].name}"
    if not candidates:
        return None, "no *_metadata.txt found in the folder"
    return None, f"{len(candidates)} *_metadata.txt candidates, none matched {base}"


def discover_fovs(raw_root: str | Path) -> list[dict[str, Any]]:
    """Walk `raw_root` and return one record per field of view.

    One OME-TIFF is one FOV. `Pos0` / `Pos1` are Micro-Manager stage positions,
    so two positions in the same folder are two FOVs of the same embryo.

    Each record carries `date`, `arm`, `embryo`, `position`, `path`,
    `metadata_path` and a `warnings` list. Records sort by path so the manifest
    is reproducible.
    """
    root = Path(raw_root)
    if not root.is_dir():
        raise FileNotFoundError(f"raw root is not a directory: {root}")

    tiffs = sorted(
        p for p in root.rglob("*") if p.is_file() and p.name.lower().endswith((".ome.tif", ".ome.tiff"))
    )
    logger.info("found %d OME-TIFF file(s) under %s", len(tiffs), root)

    records: list[dict[str, Any]] = []
    for tiff in tiffs:
        warnings: list[str] = []

        # The folder name is authoritative; the file name is the fallback.
        fields = _parse_name_fields(tiff.parent.name)
        if fields["arm"] is None:
            stem = tiff.name.split("_MMStack")[0]
            fields = _parse_name_fields(stem)
            if fields["arm"] is None:
                warnings.append(f"could not parse date/arm/embryo from {tiff.parent.name!r} or {tiff.name!r}")
            else:
                warnings.append(f"date/arm/embryo parsed from the file name, not the folder {tiff.parent.name!r}")

        pos_match = _POSITION_RE.search(tiff.name)
        position = pos_match.group("position") if pos_match else None
        if position is None:
            warnings.append(f"no PosN stage position in the file name {tiff.name!r}")

        metadata_path, meta_warning = _find_metadata_sidecar(tiff, position)
        if meta_warning:
            warnings.append(meta_warning)

        records.append(
            {
                "date": fields["date"],
                "arm": fields["arm"],
                "embryo": fields["embryo"],
                "position": position,
                "path": tiff,
                "metadata_path": metadata_path,
                "warnings": warnings,
            }
        )
    return records


# --------------------------------------------------------------------------
# OME-TIFF header probe
# --------------------------------------------------------------------------


def _local_tag(element: Any) -> str:
    """Return an XML tag without its namespace."""
    return str(element.tag).rsplit("}", 1)[-1]


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _convert(value: Any, unit: str | None, table: dict[str, float], default_unit: str) -> float | None:
    """Scale a physical size into the table's base unit."""
    number = _to_float(value)
    if number is None:
        return None
    key = (unit or default_unit).strip().lower()
    factor = table.get(key)
    if factor is None:
        logger.debug("unrecognised unit %r, treating it as %s", unit, default_unit)
        factor = table.get(default_unit, 1.0)
    return number * factor


def _axes_from_ome_sizes(dimension_order: str | None, sizes: dict[str, int]) -> str | None:
    """Derive numpy-order axes from OME DimensionOrder, dropping singleton axes.

    OME writes DimensionOrder fastest-first ("XYCZT"); numpy indexes
    slowest-first, so the string reverses. Axes of size 1 are squeezed, which is
    what `tifffile` reports for the same file.
    """
    if not dimension_order:
        return None
    reversed_order = dimension_order[::-1]
    kept = [ax for ax in reversed_order if ax in ("Y", "X") or sizes.get(ax, 1) > 1]
    return "".join(kept) or None


def probe_ome_tiff(path: str | Path) -> dict[str, Any]:
    """Read the OME-XML header of one TIFF. Never reads pixel data.

    Returns `axes`, `shape`, `dtype`, `n_channels`, `channel_names`,
    `pixel_size_um`, `z_step_um`, `time_interval_s`, plus `dimension_order`,
    `ome_sizes` and `warnings`.

    The axis layout is discovered, not assumed: CYX, CZYX, TCYX, TCZYX and
    other orders all come back as whatever the file declares.

    Raises OSError if the file cannot be opened or holds no readable series.
    A corrupt or truncated file arrives as OSError too: `tifffile.TiffFileError`
    derives from Exception, not OSError, so callers that catch only OSError
    would otherwise see a traceback instead of a per-file error.
    """
    tiff_path = Path(path)
    try:
        return _probe_ome_tiff(tiff_path)
    except (tifffile.TiffFileError, EOFError, struct.error) as exc:
        raise OSError(f"not a readable TIFF: {exc}") from exc


def _probe_ome_tiff(tiff_path: Path) -> dict[str, Any]:
    """Body of `probe_ome_tiff`, without the error translation."""
    warnings: list[str] = []
    result: dict[str, Any] = {
        "axes": None,
        "shape": None,
        "dtype": None,
        "n_channels": None,
        "channel_names": [],
        "pixel_size_um": None,
        "z_step_um": None,
        "time_interval_s": None,
        "dimension_order": None,
        "ome_sizes": {},
        "warnings": warnings,
    }

    # _multifile=False keeps a multi-file OME series from opening sibling
    # positions: one call describes exactly one FOV.
    with tifffile.TiffFile(tiff_path, _multifile=False) as tif:
        if not tif.is_ome:
            warnings.append("file is not OME-TIFF; axes and pixel size come from the TIFF series alone")

        ome_xml = tif.ome_metadata if tif.is_ome else None
        sizes: dict[str, int] = {}
        if ome_xml:
            try:
                root = ET.fromstring(ome_xml)
                pixels = next((el for el in root.iter() if _local_tag(el) == "Pixels"), None)
                if pixels is None:
                    warnings.append("OME-XML has no Pixels element")
                else:
                    attrib = pixels.attrib
                    result["dimension_order"] = attrib.get("DimensionOrder")
                    for axis in ("X", "Y", "Z", "C", "T"):
                        size = attrib.get(f"Size{axis}")
                        if size is not None:
                            try:
                                sizes[axis] = int(size)
                            except ValueError:
                                warnings.append(f"OME Size{axis}={size!r} is not an integer")
                    result["ome_sizes"] = sizes

                    result["pixel_size_um"] = _convert(
                        attrib.get("PhysicalSizeX"), attrib.get("PhysicalSizeXUnit"), _UNIT_TO_UM, "µm"
                    )
                    result["z_step_um"] = _convert(
                        attrib.get("PhysicalSizeZ"), attrib.get("PhysicalSizeZUnit"), _UNIT_TO_UM, "µm"
                    )
                    result["time_interval_s"] = _convert(
                        attrib.get("TimeIncrement"), attrib.get("TimeIncrementUnit"), _UNIT_TO_S, "s"
                    )

                    names: list[str] = []
                    for channel in (el for el in pixels.iter() if _local_tag(el) == "Channel"):
                        names.append(channel.attrib.get("Name") or channel.attrib.get("ID") or "")
                    result["channel_names"] = names
            except ET.ParseError as exc:
                warnings.append(f"OME-XML did not parse: {exc}")

        # Axis layout, shape and dtype. Reading .axes/.shape/.dtype walks the
        # IFD chain only; no pixel buffer is touched.
        if not tif.series:
            raise OSError(f"no readable image series in {tiff_path}")
        series = tif.series[0]
        result["axes"] = series.axes
        result["shape"] = tuple(int(n) for n in series.shape)
        result["dtype"] = str(series.dtype)
        if len(tif.series) > 1:
            warnings.append(f"{len(tif.series)} series in the file; probed series 0 only")

        derived = _axes_from_ome_sizes(result["dimension_order"], sizes)
        if derived and result["axes"] and derived != result["axes"]:
            warnings.append(f"axes disagree: tifffile says {result['axes']}, OME-XML implies {derived}")

        # Channel count: prefer OME SizeC, fall back to the axes layout.
        if "C" in sizes:
            result["n_channels"] = sizes["C"]
        elif result["axes"] and "C" in result["axes"]:
            result["n_channels"] = result["shape"][result["axes"].index("C")]
        else:
            result["n_channels"] = 1
            warnings.append("no C axis found; assuming a single channel")

        # The Micro-Manager binary header can name channels the OME-XML omits.
        if not any(result["channel_names"]):
            mm_summary = (tif.micromanager_metadata or {}).get("Summary", {}) if tif.is_micromanager else {}
            mm_names = mm_summary.get("ChNames") if isinstance(mm_summary, dict) else None
            if mm_names:
                result["channel_names"] = [str(n) for n in mm_names]
                warnings.append("channel names came from the Micro-Manager header, not the OME-XML")

    if result["n_channels"] and len(result["channel_names"]) != result["n_channels"]:
        warnings.append(
            f"{len(result['channel_names'])} channel name(s) for {result['n_channels']} channel(s)"
        )
    return result


# --------------------------------------------------------------------------
# Micro-Manager `_metadata.txt`
# --------------------------------------------------------------------------


class _JsonMemberReader:
    """Stream the top-level members of a large JSON object.

    The Micro-Manager `_metadata.txt` is one JSON object whose first member is
    the Summary block and whose remaining members are one block per acquired
    plane. The files run 0.8-1.2 MB, and the Summary sits at the head, so this
    reader pulls fixed-size chunks and yields members as it completes them. The
    buffer is trimmed after every member, which keeps resident memory near one
    chunk plus one member instead of the whole file.
    """

    def __init__(self, path: str | Path, chunk_size: int = 1 << 16) -> None:
        self._path = Path(path)
        self._chunk_size = chunk_size
        self._buf = ""
        self._pos = 0
        self._eof = False
        self._fh: Any = None
        self.bytes_read = 0

    def __enter__(self) -> "_JsonMemberReader":
        self._fh = open(self._path, "r", encoding="utf-8", errors="replace")
        return self

    def __exit__(self, *exc_info: Any) -> None:
        if self._fh is not None:
            self._fh.close()

    def _fill(self) -> bool:
        """Append one chunk. Returns False at end of file."""
        if self._eof:
            return False
        data = self._fh.read(self._chunk_size)
        if not data:
            self._eof = True
            return False
        self._buf += data
        self.bytes_read += len(data)
        return True

    def _ensure(self, count: int = 1) -> bool:
        while len(self._buf) - self._pos < count:
            if not self._fill():
                return False
        return True

    def _peek_non_space(self, skip: str = "") -> str | None:
        while True:
            if not self._ensure(1):
                return None
            char = self._buf[self._pos]
            if char.isspace() or char in skip:
                self._pos += 1
                continue
            return char

    def _scan_raw_value(self) -> str | None:
        """Return the raw text of the value at the cursor and step past it.

        Skips leading whitespace first: an indented file puts a space between
        the colon and the value, and a space would send an object down the
        scalar branch below.
        """
        opener = self._peek_non_space()
        if opener is None:
            return None
        start = self._pos
        index = start
        depth = 0
        in_string = False
        escaped = False

        if opener in "{[":
            while True:
                if index >= len(self._buf):
                    if not self._fill():
                        return None  # truncated file
                    continue
                char = self._buf[index]
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        in_string = False
                elif char == '"':
                    in_string = True
                elif char in "{[":
                    depth += 1
                elif char in "}]":
                    depth -= 1
                    if depth == 0:
                        self._pos = index + 1
                        return self._buf[start : self._pos]
                index += 1

        # A string or a bare scalar: stop at the delimiter that ends the member.
        while True:
            if index >= len(self._buf):
                if not self._fill():
                    if index > start:  # tolerate a scalar at end of file
                        self._pos = index
                        return self._buf[start:index]
                    return None
                continue
            char = self._buf[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                    self._pos = index + 1
                    return self._buf[start : self._pos]
            elif char == '"':
                in_string = True
            elif char in ",}]":
                self._pos = index
                return self._buf[start:index]
            index += 1

    def members(self, max_members: int | None = None) -> Iterator[tuple[str, str]]:
        """Yield `(key, raw_value_text)` for top-level members, in file order."""
        if self._peek_non_space() != "{":
            return
        self._pos += 1  # step over the root brace

        yielded = 0
        while True:
            if max_members is not None and yielded >= max_members:
                return
            char = self._peek_non_space(skip=",")
            if char is None or char == "}":
                return
            if char != '"':
                return  # not an object member; stop rather than guess
            key_text = self._scan_raw_value()
            if key_text is None:
                return
            try:
                key = json.loads(key_text)
            except json.JSONDecodeError:
                return
            if self._peek_non_space() != ":":
                return
            self._pos += 1
            value_text = self._scan_raw_value()
            if value_text is None:
                return
            yield str(key), value_text
            yielded += 1
            # Drop the consumed prefix so the buffer stays small.
            self._buf = self._buf[self._pos :]
            self._pos = 0


def _first_present(mapping: dict[str, Any], keys: tuple[str, ...]) -> tuple[str | None, Any]:
    """Return the first (key, value) present and non-empty, trying each spelling."""
    for key in keys:
        if key in mapping:
            value = mapping[key]
            if value not in (None, "", [], {}):
                return key, value
    return None, None


def _search_key(mapping: dict[str, Any], pattern: str) -> tuple[str | None, Any]:
    """Return the first (key, value) whose key matches a regex."""
    regex = re.compile(pattern, re.IGNORECASE)
    for key, value in mapping.items():
        if regex.search(key) and value not in (None, "", [], {}):
            return key, value
    return None, None


def _normalise_binning(value: Any) -> str | None:
    """Render a binning value as a string. Micro-Manager writes 1, "1" or "1x1"."""
    if value in (None, "", [], {}):
        return None
    if isinstance(value, dict):  # some versions wrap properties
        value = value.get("PropVal", value.get("scalar", value))
    text = str(value).strip()
    return text or None


def _channel_label_for_block(
    block_key: str, block: dict[str, Any], names: list[str]
) -> tuple[str | None, str]:
    """Name the channel a per-plane block belongs to.

    Returns `(label, source)`. The block key is the primary source: real
    acquisitions key each block `FrameKey-<frame>-<channel>-<slice>` and carry no
    channel identity in the body at all, so the middle integer mapped through
    `ChNames` is the only correct answer. The body lookups stay as a fallback for
    files that do write `Channel` or `ChannelIndex`.
    """
    match = _FRAMEKEY_RE.match(block_key)
    if match is not None:
        index = int(match.group("channel"))
        if index < len(names) and names[index]:
            return names[index], f"block key {block_key.split('-')[0]}-*-{index}-* via ChNames"
        return f"ch{index}", f"block key channel index {index} (no ChNames entry)"

    label_key, label = _first_present(block, ("Channel", "ChannelName", "Channel-Label"))
    if label not in (None, "", [], {}):
        return str(label), f"block body {label_key}"

    index_key, index = _first_present(block, ("ChannelIndex", "ChannelIdx"))
    if isinstance(index, (int, float)):
        position = int(index)
        if position < len(names) and names[position]:
            return names[position], f"block body {index_key} via ChNames"
        return f"ch{position}", f"block body {index_key}"

    return None, "no channel identity in the block key or body"


def check_calibration_plausibility(
    pixel_size_um: float | None,
    z_step_um: float | None,
    max_ratio: float = _MAX_PLAUSIBLE_Z_TO_XY_RATIO,
) -> str | None:
    """Flag a lateral pixel size that cannot go with the z step. Returns a warning.

    Micro-Manager copies whatever calibration the pixel-size preset last held,
    so `PhysicalSizeX` is often stale while the z step is correct. A z step more
    than `max_ratio` times the lateral pixel size is the signature: it pairs a
    low-magnification overview stack with a high-magnification lateral figure.

    This reports the suspicion and does not correct anything. The scale bar of
    any downstream figure depends on `pixel_size_um`, so resolve it against the
    image before using either number.
    """
    if not pixel_size_um or not z_step_um or pixel_size_um <= 0 or z_step_um <= 0:
        return None
    ratio = z_step_um / pixel_size_um
    if ratio <= max_ratio:
        return None
    return (
        f"implausible calibration: z_step_um={z_step_um:g} is {ratio:.0f}x the "
        f"lateral pixel_size_um={pixel_size_um:g} (over {max_ratio:g}x). "
        "The lateral calibration is probably stale Micro-Manager metadata. "
        "Resolve pixel_size_um against the image before drawing a scale bar."
    )


def _channel_names_from_summary(summary: dict[str, Any]) -> tuple[list[str], str | None]:
    """Read the channel-name list out of a Summary block."""
    key, value = _first_present(summary, ("ChNames", "ChannelNames", "ChName", "Channels"))
    names: list[str] = []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):  # a list of channel objects
                names.append(str(item.get("Name") or item.get("Label") or item.get("Config") or ""))
            else:
                names.append(str(item))
    elif isinstance(value, str):
        names = [value]
    return names, (key if names else None)


def _summary_exposures(summary: dict[str, Any], names: list[str]) -> tuple[dict[str, float], str | None]:
    """Read exposures from the Summary, if it carries any."""
    exposures: dict[str, float] = {}
    key, value = _first_present(
        summary, ("ChExposures", "ChannelExposures", "Exposures", "Exposure-ms_per_channel")
    )
    if isinstance(value, list):
        for index, item in enumerate(value):
            number = _to_float(item)
            if number is not None:
                exposures[names[index] if index < len(names) else f"ch{index}"] = number
        if exposures:
            return exposures, key

    # A single Summary-level exposure applies to every channel.
    key, value = _first_present(summary, ("Exposure-ms", "Exposure", "ExposureMs", "Core-Exposure"))
    number = _to_float(value.get("PropVal") if isinstance(value, dict) else value)
    if number is not None:
        for index in range(max(len(names), 1)):
            exposures[names[index] if index < len(names) else f"ch{index}"] = number
        return exposures, f"{key} (Summary-level, applied to every channel)"
    return {}, None


def parse_mm_metadata(path: str | Path, max_frame_blocks: int = 64) -> dict[str, Any]:
    """Read a Micro-Manager `_metadata.txt` without loading it whole.

    Returns `exposure_ms_per_channel`, `binning`, `objective`, `channel_names`,
    `declared_counts`, `pixel_size_um`, `z_step_um`, `time_interval_s`,
    `found_keys`, `bytes_read` and `warnings`.

    Exposure usually lives in the per-plane blocks rather than the Summary, so
    when the Summary has no exposure this reads following blocks to harvest one
    exposure per channel, up to `max_frame_blocks`. The channel each block
    belongs to comes from the block key (`FrameKey-<frame>-<channel>-<slice>`),
    because real acquisitions put no channel identity in the block body at all.
    Reading stops as soon as every channel in `ChNames` has an exposure; a block
    body can run tens of kilobytes, so the early stop matters.

    Every lookup tries several spellings and records the one that matched under
    `found_keys`. A miss is recorded in `warnings`, never raised.
    """
    meta_path = Path(path)
    warnings: list[str] = []
    found: dict[str, str] = {}
    result: dict[str, Any] = {
        "exposure_ms_per_channel": {},
        "binning": None,
        "objective": None,
        "channel_names": [],
        "declared_counts": {},
        "pixel_size_um": None,
        "z_step_um": None,
        "time_interval_s": None,
        "found_keys": found,
        "bytes_read": 0,
        "warnings": warnings,
    }
    if not meta_path.is_file():
        warnings.append(f"metadata file missing: {meta_path}")
        return result

    summary: dict[str, Any] = {}
    names: list[str] = []
    names_key: str | None = None
    frame_blocks: list[tuple[str, dict[str, Any]]] = []
    summary_exposures: dict[str, float] = {}
    summary_exposure_key: str | None = None
    block_exposures: dict[str, float] = {}
    block_exposure_source: str | None = None

    with _JsonMemberReader(meta_path) as reader:
        for key, raw in reader.members(max_members=1 + max_frame_blocks):
            try:
                value = json.loads(raw)
            except json.JSONDecodeError as exc:
                warnings.append(f"member {key!r} did not parse: {exc}")
                continue
            if key == "Summary" and isinstance(value, dict):
                summary = value
                names, names_key = _channel_names_from_summary(summary)
                summary_exposures, summary_exposure_key = _summary_exposures(summary, names)
                continue
            if not isinstance(value, dict):
                continue
            frame_blocks.append((key, value))
            if summary_exposures:
                # The Summary answered exposure; one block still serves the
                # binning and pixel-size fallbacks below.
                break

            label, label_source = _channel_label_for_block(key, value, names)
            exposure_key, exposure_value = _first_present(
                value, ("Exposure-ms", "Exposure", "ExposureMs", "Camera-Exposure")
            )
            number = _to_float(
                exposure_value.get("PropVal") if isinstance(exposure_value, dict) else exposure_value
            )
            if label is not None and number is not None and label not in block_exposures:
                block_exposures[label] = number
                block_exposure_source = f"frame-block:{exposure_key} + {label_source}"
            # Stop as soon as every declared channel has an exposure. A block
            # runs tens of kilobytes, so reading further is pure waste.
            if names and all(name in block_exposures for name in names):
                break
        result["bytes_read"] = reader.bytes_read

    if not summary:
        warnings.append("no Summary block found in the metadata file")

    # -- channel names ----------------------------------------------------
    if names_key:
        found["channel_names"] = names_key
    if not names:
        warnings.append("no channel names in the Summary (tried ChNames, ChannelNames, ChName, Channels)")
    result["channel_names"] = names

    # -- declared frame / slice / channel / position counts ----------------
    counts: dict[str, int] = {}
    for label, spellings in (
        ("frames", ("Frames", "nFrames", "NumFrames", "Time")),
        ("slices", ("Slices", "nSlices", "NumSlices", "z")),
        ("channels", ("Channels", "nChannels", "NumChannels")),
        ("positions", ("Positions", "nPositions", "NumPositions")),
    ):
        key, value = _first_present(summary, spellings)
        if isinstance(value, (int, float)):
            counts[label] = int(value)
            found[f"count_{label}"] = key or ""
    # Micro-Manager 2 also declares the intended shape in a nested dict.
    intended = summary.get("IntendedDimensions")
    if isinstance(intended, dict):
        for label, inner in (("frames", "time"), ("slices", "z"), ("channels", "channel"), ("positions", "position")):
            if label not in counts and isinstance(intended.get(inner), (int, float)):
                counts[label] = int(intended[inner])
                found[f"count_{label}"] = f"IntendedDimensions.{inner}"
    if not counts:
        warnings.append("no frame/slice/channel counts in the Summary")
    result["declared_counts"] = counts

    # -- binning ----------------------------------------------------------
    key, value = _first_present(summary, ("Binning", "Core-Binning", "binning", "BinningX"))
    if value is None:
        key, value = _search_key(summary, r"binning")
    binning = _normalise_binning(value)
    if binning is None:
        for _, block in frame_blocks:
            key, value = _first_present(block, ("Binning", "Core-Binning", "Camera-Binning"))
            if value is None:
                key, value = _search_key(block, r"binning")
            binning = _normalise_binning(value)
            if binning is not None:
                key = f"frame-block:{key}"
                break
    if binning is None:
        warnings.append("no binning found in the Summary or the first frame blocks")
    else:
        found["binning"] = key or ""
    result["binning"] = binning

    # -- objective / magnification ----------------------------------------
    key, value = _first_present(
        summary,
        ("Objective", "Core-Objective", "Objective-Label", "ObjectiveLabel", "Nosepiece-Label", "TINosePiece-Label"),
    )
    if value is None:
        key, value = _search_key(summary, r"(objective|nosepiece)")
    objective = None
    if value not in (None, "", [], {}):
        objective = str(value.get("PropVal", value) if isinstance(value, dict) else value).strip() or None
    mag_key, mag = _first_present(summary, ("Magnification", "Core-Magnification", "MagnificationSwitcher-Label"))
    if objective is None and mag not in (None, "", [], {}):
        objective = f"magnification={mag}"
        key = mag_key
    elif objective is not None and mag not in (None, "", [], {}) and str(mag) not in objective:
        objective = f"{objective} (magnification={mag})"
    if objective is None:
        warnings.append("no objective or magnification found in the Summary")
    else:
        found["objective"] = key or ""
    result["objective"] = objective

    # -- pixel size -------------------------------------------------------
    # Real acquisitions keep the lateral calibration in the per-plane blocks
    # (`PixelSizeUm`), not the Summary, so the blocks are a first-class source
    # here rather than a last resort.
    key, value = _first_present(summary, ("PixelSize_um", "PixelSizeUm", "PixelSize"))
    pixel_size = _to_float(value.get("PropVal") if isinstance(value, dict) else value)
    if pixel_size is not None:
        found["pixel_size_um"] = key or ""
    else:
        for block_key, block in frame_blocks:
            key, value = _first_present(block, ("PixelSizeUm", "PixelSize_um", "PixelSize"))
            pixel_size = _to_float(value.get("PropVal") if isinstance(value, dict) else value)
            if pixel_size is None:
                # `PixelSizeAffine` is "sx;0;0;0;sy;0"; the first field is sx.
                key, affine = _first_present(block, ("PixelSizeAffine",))
                if isinstance(affine, str) and ";" in affine:
                    pixel_size = _to_float(affine.split(";")[0])
            if pixel_size is not None:
                found["pixel_size_um"] = f"frame-block:{key}"
                break
    result["pixel_size_um"] = pixel_size

    # -- z step and time interval ------------------------------------------
    key, value = _first_present(
        summary, ("z-step_um", "z_step_um", "zStep_um", "zStepUm", "z-step-um", "SliceThickness")
    )
    if value in (None, "", [], {}):
        key, value = _search_key(summary, r"z.?step")
    z_step = _to_float(value.get("PropVal") if isinstance(value, dict) else value)
    if z_step is not None:
        found["z_step_um"] = key or ""
    result["z_step_um"] = z_step

    key, value = _first_present(summary, ("Interval_ms", "IntervalMs", "Interval-ms"))
    interval_ms = _to_float(value.get("PropVal") if isinstance(value, dict) else value)
    if interval_ms is not None:
        found["time_interval_s"] = key or ""
        result["time_interval_s"] = interval_ms / 1000.0
    else:
        result["time_interval_s"] = None

    # -- exposure per channel ---------------------------------------------
    # Harvested during the streaming read above: the Summary when it carries
    # exposures, otherwise the per-plane blocks keyed by channel index.
    exposures = summary_exposures or block_exposures
    if summary_exposures:
        found["exposure"] = summary_exposure_key or ""
    elif block_exposures:
        found["exposure"] = block_exposure_source or ""
    if not exposures:
        warnings.append(
            f"no exposure found in the Summary or the first {len(frame_blocks)} frame block(s); "
            "cross-arm intensity comparison cannot be checked"
        )
    elif names and not all(name in exposures for name in names):
        missing = [name for name in names if name not in exposures]
        warnings.append(
            f"no exposure found for channel(s) {missing} in the first {len(frame_blocks)} frame block(s); "
            f"raise max_frame_blocks above {max_frame_blocks} if the channels are not interleaved"
        )
    result["exposure_ms_per_channel"] = exposures

    logger.debug("parsed %s: read %d of %d bytes", meta_path.name, result["bytes_read"], meta_path.stat().st_size)
    return result


# --------------------------------------------------------------------------
# Channel role classification
# --------------------------------------------------------------------------


def _role_evidence(name: str) -> set[str]:
    """Return the roles a single channel name supports."""
    lowered = name.strip().lower()
    tokens = {tok for tok in re.split(r"[^a-z0-9]+", lowered) if tok}
    roles: set[str] = set()
    for role, fragments in _ROLE_SUBSTRINGS.items():
        if any(fragment in lowered for fragment in fragments):
            roles.add(role)
    for role, token_set in _ROLE_TOKENS.items():
        if tokens & set(token_set):
            roles.add(role)
    return roles


def classify_channels(channel_names: list[str] | tuple[str, ...] | None) -> dict[str, Any]:
    """Map channel names to the `brightfield` and `gfp` roles.

    Returns `bf_index`, `gfp_index`, `confident`, `ambiguity` and `per_channel`.

    Classification uses names only. When the names do not decide the question
    this reports the ambiguity and leaves both indices None. Guessing from
    channel order would silently corrupt every downstream intensity number, and
    a wrong GFP assignment is not visible in any later plot.
    """
    names = [str(n) if n is not None else "" for n in (channel_names or [])]
    per_channel: list[dict[str, Any]] = []
    matches: dict[str, list[int]] = {"brightfield": [], "gfp": []}
    problems: list[str] = []

    for index, name in enumerate(names):
        # Role evidence wins over the uninformative pattern: "488" is a bare
        # number but names the GFP laser line, so it must not be vetoed as a
        # channel index. A name counts as uninformative only when it carries no
        # role evidence at all.
        roles = _role_evidence(name)
        uninformative = not roles and bool(_UNINFORMATIVE_RE.match(name.strip()))
        if len(roles) > 1:
            problems.append(f"channel {index} {name!r} matches both roles ({', '.join(sorted(roles))})")
            roles = set()
        for role in roles:
            matches[role].append(index)
        per_channel.append(
            {
                "index": index,
                "name": name,
                "roles": sorted(roles),
                "uninformative": uninformative,
            }
        )

    if not names:
        problems.append("no channel names available")
    uninformative_names = [c["name"] for c in per_channel if c["uninformative"]]
    if uninformative_names:
        problems.append(f"uninformative channel name(s): {', '.join(repr(n) for n in uninformative_names)}")

    indices: dict[str, int | None] = {}
    for role in ("brightfield", "gfp"):
        hits = matches[role]
        if len(hits) == 1:
            indices[role] = hits[0]
        else:
            indices[role] = None
            if not hits:
                problems.append(f"no channel matched {role}")
            else:
                problems.append(f"{len(hits)} channels matched {role} (indices {hits})")

    confident = indices["brightfield"] is not None and indices["gfp"] is not None
    return {
        "bf_index": indices["brightfield"],
        "gfp_index": indices["gfp"],
        "confident": confident,
        "ambiguity": None if confident else "; ".join(problems),
        "per_channel": per_channel,
    }
