#!/usr/bin/env python3
"""Multi-source ingest for the wet-lab validation imaging pipeline.

`_io.py` reads Micro-Manager OME-TIFF trees. The wet-lab now also produces
Leica THUNDER `.lif` files and human-exported TIFFs beside them, so a raw tree
holds three kinds of dataset at once. This module discovers and probes all
three; `_io.py` stays the authority for the Micro-Manager kind and is called,
not copied.

Six public functions:

    discover_datasets(root)                 One record per dataset, all kinds.
    probe_lif(path)                         Enumerate the series in a `.lif`.
    probe_edited_tiff(path)                 Header of one exported TIFF.
    parse_series_name(name)                 Construct hint and magnification.
    classify_channels_generic(names, n)     Map channel names to BF / FP.
    dataset_id(record, construct_slug)      Build the curated dataset name.

Three rules hold across this module, and they are the same rules `_io.py`
holds.

No probe reads pixel data. `probe_lif` reads the XML header that `readlif`
parses at open, which costs 0.03 s on a 336 MB file. `probe_edited_tiff` walks
the TIFF IFD chain. A later stage that renders or measures will read pixels;
a probe that did so would make the manifest cost as much as the analysis.

Nothing here raises on missing metadata. Leica writes different attribute sets
depending on the acquisition mode, and a human export carries whatever Fiji
last held, so each lookup records what it found and appends to `warnings` when
it finds nothing. A stage that aborts on the first odd file cannot produce the
manifest the operator needs to triage the run.

Channel roles are never inferred from channel order. `classify_channels_generic`
reports an ambiguity instead of guessing, because a wrong fluorescence-channel
assignment is invisible in every downstream plot: the numbers come out, they
are plausible, and they are wrong.

Importing this module: `import _io` does not work, so this module loads its
sibling by file path the way `01_probe.py` does. `_io` is a CPython builtin --
the C accelerator behind the stdlib `io` -- and builtin modules outrank every
`sys.path` entry.

    import importlib.util
    spec = importlib.util.spec_from_file_location("wetlab_validation_ingest", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

`_ingest` is not a builtin, so `import _ingest` works when this directory is on
`sys.path`. Load it by path anyway, for the same reason every other stage does.

Reader choice: `readlif`. It is pure Python, needs no other package, reads only
the XML header at open, and exposes that header as `LifFile.xml_root`. The
Leica optics block -- total magnification, objective, numerical aperture, the
per-channel filter cube and exposure -- lives in that XML and no wrapper
surfaces it, so direct access to the tree is what makes `probe_lif` useful.
`bioio-lif` and `aicsimageio` would each pull xarray, dask and ome-types to
deliver less metadata. Bio-Formats needs a JVM and is not an option here.
"""

from __future__ import annotations

import importlib.util
import logging
import re
import struct
import sys
from pathlib import Path
from typing import Any

import tifffile

logger = logging.getLogger(__name__)

# The reporter in this experiment. Recorded as metadata, never inferred from a
# file: the Leica filter cube is named "ET GFP" and passes any green
# fluorophore, so the cube name is not evidence of which one was used. The
# driver stage attaches this; `probe_lif` reports only what the file says.
REPORTER_FLUOROPHORE = "mNeonGreen"

# Channel roles this module assigns. `FP` covers the fluorescent reporter
# whatever the fluorophore, so a change of reporter does not rename an
# identifier that has already been written into an output tree.
ROLE_BF = "BF"
ROLE_FP = "FP"

# Microscope folder names to normalise. The raw tree holds both `thunder/` and
# `THUNDER/`, on different dates, for the same instrument.
_SCOPE_ALIASES = {
    "thunder": "thunder",
    "falcon": "falcon",
}

# Leica dimension identifiers, from the DimID attribute of DimensionDescription.
_LEICA_DIM_X = "1"
_LEICA_DIM_Y = "2"
_LEICA_DIM_Z = "3"
_LEICA_DIM_T = "4"
_LEICA_DIM_M = "10"

# A date in a path component: 2026-08-10, 2026_08_10 or 20260810.
_DATE_RE = re.compile(r"(?<!\d)(?P<y>\d{4})[-_]?(?P<m>\d{2})[-_]?(?P<d>\d{2})(?!\d)")

# The magnification token the operator types into a Leica series name: 4x,
# 6.3x, 8x. Anchored on a token boundary so the `10` of `Image010` cannot
# become a magnification.
_MAGNIFICATION_RE = re.compile(r"(?:^|[^0-9A-Za-z])(?P<value>\d+(?:\.\d+)?)\s*[xX](?![0-9A-Za-z])")

# Fiji names a plain export after the series and appends `(RGB)` when it wrote
# a colour composite. Windows and Fiji both disambiguate a repeated name with a
# trailing `-1`.
_RGB_MARKER_RE = re.compile(r"\(\s*rgb\s*\)", re.IGNORECASE)
# A Leica export carries the source file in its own name:
#     20260810_agenticCRE_noto_V2.lif - tbxta-mounted-4x (RGB).tif
_LIF_EXPORT_RE = re.compile(r"^(?P<lif>.+\.lif)\s+-\s+(?P<series>.+)$", re.IGNORECASE)

# Trailing tokens that describe the acquisition rather than the specimen, and
# so must come off before what remains can be called a construct hint. Order
# does not matter; stripping repeats until nothing more comes off.
_STRUCTURAL_TOKENS = frozenset({"mounted", "mount", "rgb", "composite", "merge", "merged", "snap"})
# `Image002`, `Series005`, `Pos0`, `Region3`: an acquisition counter Leica or
# Micro-Manager generated, not part of the specimen name.
_COUNTER_TOKEN_RE = re.compile(r"^(?:image|series|pos|position|region|frame|tile)\d+$", re.IGNORECASE)
# A bare number used as a replicate index.
_NUMERIC_TOKEN_RE = re.compile(r"^\d+$")
# Fluorophore abbreviations that appear in a series name. Named, not invented:
# each is recorded under `fluorophore_hint` rather than dropped, so the driver
# can see what the operator wrote.
_FLUOROPHORE_TOKENS = {
    "mng": "mNeonGreen",
    "mneongreen": "mNeonGreen",
    "neongreen": "mNeonGreen",
    "gfp": "GFP",
    "egfp": "eGFP",
    "sfgfp": "sfGFP",
    "mstaygold": "mStayGold",
    "staygold": "mStayGold",
    "ebfp": "EBFP",
    "mcherry": "mCherry",
    "mscarlet": "mScarlet",
    "tdtomato": "tdTomato",
}

# Leica channel vocabulary, on top of the vocabulary `_io.classify_channels`
# already holds. Leica names a widefield channel by its display LUT and its
# filter cube, not by the fluorophore, so the evidence looks different from a
# Micro-Manager channel preset.
#
# `Gray` is the LUT of the transmitted-light channel and `Empty` is its filter
# cube position -- no cube in the path means no fluorescence excitation. `TL`
# and `IL` are the transmitted- and incident-light shutters, which is the
# mechanism rather than a naming convention and so the strongest evidence
# available.
#
# `FREE` is deliberately absent. It is Leica's `ContrastingMethodName` and it
# is written on both channels, so reading it as brightfield evidence put both
# roles on the fluorescence channel and made all 20 series of this file
# undecidable. A token that appears on every channel cannot separate channels.
_LEICA_ROLE_SUBSTRINGS: dict[str, tuple[str, ...]] = {
    ROLE_BF: ("gray", "grey", "empty cube", "no cube", "transmitted light"),
    ROLE_FP: ("et gfp", "gfp cube", "mneongreen", "neongreen", "emission"),
}
_LEICA_ROLE_TOKENS: dict[str, tuple[str, ...]] = {
    ROLE_BF: ("gray", "grey", "empty", "tl"),
    ROLE_FP: ("green", "il", "mng", "gfp"),
}

# `_io` names its two roles `brightfield` and `gfp`. This module names them
# `BF` and `FP`, because the reporter is mNeonGreen rather than GFP and the
# role has to outlive the choice of fluorophore.
_IO_ROLE_TO_ROLE = {"brightfield": ROLE_BF, "gfp": ROLE_FP}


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


# --------------------------------------------------------------------------
# Series-name parsing
# --------------------------------------------------------------------------


def _tokenise(name: str) -> list[str]:
    """Split a series name into tokens on `-`, `_`, whitespace and dots.

    A magnification token holds a decimal point (`6.3x`), so the split protects
    a digit-dot-digit run before it breaks on dots.
    """
    protected = re.sub(r"(?<=\d)\.(?=\d)", "\x00", name)
    parts = [p for p in re.split(r"[\s\-_.]+", protected) if p]
    return [p.replace("\x00", ".") for p in parts]


def parse_series_name(name: str) -> dict[str, Any]:
    """Pull a construct hint and a magnification out of a Leica series name.

    The operator types these names at the microscope, so they are informal but
    consistent in shape: a specimen label, the word `mounted` when the embryo
    was mounted rather than free, the zoom setting, and a counter.

        tbxta-mounted-4x            -> tbxta,  4.0x
        random-mounted-6.3x-001-1   -> random, 6.3x
        c02-mounted-8x              -> c02,    8.0x
        HS_T3_mounted-6.3x-002      -> HS_T3,  6.3x

    Returns `construct_hint`, `magnification`, `mounted`, `fluorophore_hint`,
    `series_counter`, `duplicate_index`, `tokens` and `warnings`. Every field
    the name does not carry comes back None. Nothing is inferred from a field
    that is absent.

    The construct hint is what remains after trailing structural tokens come
    off: the magnification, `mounted`, an acquisition counter such as
    `Image002`, a bare replicate number, and a fluorophore abbreviation.
    Stripping only from the end protects a leading token that looks structural
    but is part of the specimen label -- the `T3` of `HS_T3` survives because
    it is not purely numeric, and the `02` of `c02` survives because no
    separator precedes it.

    The magnification here is the number the operator read off the zoom knob.
    It is a cross-check on the pixel size, not a measurement: on this file the
    series named `4x` records a total magnification of 3.296 in its own
    metadata. Prefer `probe_lif`'s `magnification`, which the microscope wrote.
    """
    warnings: list[str] = []
    text = str(name or "")
    result: dict[str, Any] = {
        "series_name": text,
        "construct_hint": None,
        "magnification": None,
        "mounted": False,
        "fluorophore_hint": None,
        "series_counter": None,
        "duplicate_index": None,
        "tokens": [],
        "warnings": warnings,
    }
    if not text.strip():
        warnings.append("empty series name")
        return result

    # The `(RGB)` marker is a Fiji export flag, not part of the series name.
    stripped = _RGB_MARKER_RE.sub(" ", text)
    tokens = _tokenise(stripped)
    result["tokens"] = list(tokens)

    match = _MAGNIFICATION_RE.search(stripped)
    if match:
        try:
            result["magnification"] = float(match.group("value"))
        except ValueError:  # pragma: no cover - the regex only matches numbers
            warnings.append(f"magnification token {match.group('value')!r} is not a number")

    # Walk the tokens from the end, removing what describes the acquisition.
    # The first removal that yields a bare number is the duplicate index a
    # second export of the same series picks up; a three-digit number is the
    # counter Leica appends to a repeated series name.
    numeric_tail: list[str] = []
    kept = list(tokens)
    while kept:
        token = kept[-1]
        lowered = token.lower()
        if lowered in _STRUCTURAL_TOKENS:
            result["mounted"] = result["mounted"] or lowered.startswith("mount")
            kept.pop()
            continue
        if _MAGNIFICATION_RE.fullmatch(token) or re.fullmatch(r"\d+(?:\.\d+)?[xX]", token):
            kept.pop()
            continue
        if _COUNTER_TOKEN_RE.match(token):
            kept.pop()
            continue
        if _NUMERIC_TOKEN_RE.match(token):
            numeric_tail.insert(0, token)
            kept.pop()
            continue
        if lowered in _FLUOROPHORE_TOKENS:
            result["fluorophore_hint"] = _FLUOROPHORE_TOKENS[lowered]
            kept.pop()
            continue
        break

    # `mounted` can also sit mid-name, before the magnification.
    if any(t.lower().startswith("mount") for t in tokens):
        result["mounted"] = True

    # Of the trailing numbers, a zero-padded one is the series counter and a
    # short one is the export duplicate index. `...-001-1` carries both.
    for token in numeric_tail:
        if len(token) >= 3 and result["series_counter"] is None:
            result["series_counter"] = token
        elif result["duplicate_index"] is None:
            result["duplicate_index"] = token
        else:
            warnings.append(f"more trailing numbers than expected in {text!r}: {numeric_tail}")
            break

    if kept:
        # Rejoin with the separator the original name used between the kept
        # tokens, so `HS_T3` does not come back as `HS-T3`.
        result["construct_hint"] = _rejoin(text, kept)
    else:
        warnings.append(f"no construct hint left in {text!r} after removing acquisition tokens")

    if result["magnification"] is None:
        warnings.append(f"no magnification token in {text!r}")
    return result


def _rejoin(original: str, tokens: list[str]) -> str:
    """Rebuild a prefix of `original` from its first `len(tokens)` tokens.

    Reads the separators back out of the original string so an underscore stays
    an underscore. Falls back to joining on `_` when the tokens cannot be found
    in order, which happens only if a caller passes tokens from another name.
    """
    cursor = 0
    end = 0
    for token in tokens:
        index = original.find(token, cursor)
        if index < 0:
            return "_".join(tokens)
        end = index + len(token)
        cursor = end
    return original[:end]


# --------------------------------------------------------------------------
# Channel role classification
# --------------------------------------------------------------------------


def _leica_role_evidence(name: str) -> set[str]:
    """Return the roles one channel name supports under Leica conventions."""
    lowered = name.strip().lower()
    tokens = {tok for tok in re.split(r"[^a-z0-9]+", lowered) if tok}
    roles: set[str] = set()
    for role, fragments in _LEICA_ROLE_SUBSTRINGS.items():
        if any(fragment in lowered for fragment in fragments):
            roles.add(role)
    for role, token_set in _LEICA_ROLE_TOKENS.items():
        if tokens & set(token_set):
            roles.add(role)
    return roles


def _io_role_evidence(name: str) -> tuple[set[str], str | None]:
    """Ask `_io` what roles a name supports, translated into BF / FP.

    Reaches for `_io._role_evidence` so the two modules share one vocabulary.
    That name is private, so a future refactor of `_io` could remove it; this
    degrades to the Leica table alone and returns a warning rather than
    raising, because a channel-name vocabulary is not worth an import error at
    the top of a pipeline stage.
    """
    evidence_fn = getattr(_io, "_role_evidence", None)
    if evidence_fn is None:
        return set(), "the shared _io channel vocabulary is unavailable; used the Leica table alone"
    return {_IO_ROLE_TO_ROLE[r] for r in evidence_fn(name) if r in _IO_ROLE_TO_ROLE}, None


def _is_uninformative(name: str) -> bool:
    """True when a channel name carries no role information at all."""
    pattern = getattr(_io, "_UNINFORMATIVE_RE", None)
    text = name.strip()
    if pattern is not None:
        return bool(pattern.match(text))
    return bool(re.match(r"^(default|channel[\s_-]*\d*|ch[\s_-]*\d*|c\d*|\d+|none|unknown|)$", text, re.I))


def classify_channels_generic(
    channel_names: list[str] | tuple[str, ...] | None,
    n_channels: int | None = None,
) -> dict[str, Any]:
    """Map channel names to the `BF` and `FP` roles.

    Returns `bf_index`, `fp_index`, `confident`, `ambiguity`, `per_channel` and
    `vocabulary_warnings`.

    Works on names only, and on the union of two vocabularies: the one
    `_io.classify_channels` uses for Micro-Manager channel presets, and a Leica
    extension for widefield channels named by their display LUT and filter cube
    (`Gray` and an empty cube position for transmitted light, `Green` and an
    `ET GFP` cube for the reporter).

    When the names do not decide the question this reports the ambiguity and
    leaves both indices None, which is `_io.classify_channels`'s rule and holds
    for the same reason. Channel order is not evidence. Leica happens to write
    transmitted light first on this instrument and Micro-Manager happens to do
    the same, and a rule built on that coincidence would fail silently the
    first time an operator reordered the channel list -- every intensity number
    downstream would still be a number, and it would be the wrong channel.

    `n_channels` is the count the file header declares. Passing it lets this
    catch the case where the names and the data disagree: two channels of
    pixels described by one name means the second channel is unidentified, so
    the result is an ambiguity even when the one name it has is unambiguous.
    """
    names = [str(n) if n is not None else "" for n in (channel_names or [])]
    per_channel: list[dict[str, Any]] = []
    matches: dict[str, list[int]] = {ROLE_BF: [], ROLE_FP: []}
    problems: list[str] = []
    vocabulary_warnings: list[str] = []

    for index, name in enumerate(names):
        io_roles, vocab_warning = _io_role_evidence(name)
        if vocab_warning and vocab_warning not in vocabulary_warnings:
            vocabulary_warnings.append(vocab_warning)
        roles = io_roles | _leica_role_evidence(name)
        # Role evidence wins over the uninformative pattern, as in `_io`: a
        # name counts as uninformative only when it carries no evidence at all.
        uninformative = not roles and _is_uninformative(name)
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
    if n_channels is not None and names and len(names) != n_channels:
        problems.append(f"{len(names)} channel name(s) for {n_channels} channel(s) of pixel data")
    if n_channels is not None and not names:
        problems.append(f"{n_channels} channel(s) of pixel data and no channel names")

    indices: dict[str, int | None] = {}
    for role in (ROLE_BF, ROLE_FP):
        hits = matches[role]
        if len(hits) == 1:
            indices[role] = hits[0]
        else:
            indices[role] = None
            if not hits:
                problems.append(f"no channel matched {role}")
            else:
                problems.append(f"{len(hits)} channels matched {role} (indices {hits})")

    confident = indices[ROLE_BF] is not None and indices[ROLE_FP] is not None
    return {
        "bf_index": indices[ROLE_BF],
        "fp_index": indices[ROLE_FP],
        "confident": confident,
        "ambiguity": None if confident else "; ".join(problems),
        "per_channel": per_channel,
        "vocabulary_warnings": vocabulary_warnings,
    }


# --------------------------------------------------------------------------
# Leica `.lif` probe
# --------------------------------------------------------------------------


def _load_readlif() -> Any:
    """Import `readlif.reader`, with an actionable message when it is absent.

    `readlif` is not in the `viscy` environment. It installs into the sibling
    library directory the pipeline already uses and arrives through
    `PYTHONPATH`, so a missing import is a setup problem the message should
    name rather than a bug.
    """
    try:
        from readlif.reader import LifFile  # noqa: PLC0415 - optional dependency
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise ImportError(
            "readlif is required to read Leica .lif files and is not importable. "
            "Install it beside the other pipeline libraries and put that directory "
            "on PYTHONPATH:\n"
            "  PYLIBS=/hpc/scratch/group.data.science/yang-joon.kim/"
            "agenticCRE-validation-pylibs\n"
            "  pip install --target=\"$PYLIBS\" --no-deps readlif\n"
            "  export PYTHONPATH=\"$PYLIBS:$PYTHONPATH\"\n"
            f"original error: {exc}"
        ) from exc
    return LifFile


def _leica_float(value: Any) -> float | None:
    """Parse a Leica numeric attribute. They are written in C locale."""
    if value is None:
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def _leica_dimensions(image_element: Any) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Read the DimensionDescription blocks of one series.

    Returns a map from Leica DimID to `{n, length_um, step_um}`, and warnings.

    `Length` spans the distance between the first and last pixel centre, so the
    step is `Length / (N - 1)` rather than `Length / N`. That is not a guess:
    on this file the formula reproduces `readlif`'s own `scale` to every digit,
    and it reproduces the `XResolution` Leica's exporter wrote into the derived
    TIFFs. The `Length / N` form is off by one part in 2048, which is small
    enough to survive a casual check and large enough to move a scale bar.
    """
    warnings: list[str] = []
    dims: dict[str, dict[str, Any]] = {}
    for node in image_element.iter("DimensionDescription"):
        attrib = node.attrib
        dim_id = str(attrib.get("DimID", ""))
        count = attrib.get("NumberOfElements")
        try:
            n_elements = int(count) if count is not None else None
        except ValueError:
            n_elements = None
            warnings.append(f"DimID {dim_id}: NumberOfElements={count!r} is not an integer")

        length = _leica_float(attrib.get("Length"))
        unit = str(attrib.get("Unit", "")).strip()
        length_um: float | None = None
        if length is not None:
            if unit == "m":
                length_um = length * 1e6
            elif unit in ("um", "µm", ""):
                length_um = length
                if not unit:
                    warnings.append(f"DimID {dim_id}: Length has no Unit; read it as micrometres")
            elif unit == "s":
                length_um = None  # a time axis; the caller handles DimID 4
            else:
                warnings.append(f"DimID {dim_id}: unrecognised Length unit {unit!r}; ignored the length")

        step_um: float | None = None
        if length_um is not None and n_elements is not None and n_elements > 1:
            step_um = length_um / (n_elements - 1)

        dims[dim_id] = {
            "n": n_elements,
            "length_um": length_um,
            "step_um": step_um,
            "unit": unit,
            "raw_length": length,
        }
    if not dims:
        warnings.append("no DimensionDescription blocks; shape and pixel size are unavailable")
    return dims, warnings


def _leica_channels(image_element: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """Describe each channel of one series from the Leica XML.

    Two blocks describe a widefield channel and they are keyed differently.
    `ChannelDescription` carries the display LUT and the bit depth, in channel
    order. `WideFieldChannelInfo` carries the filter cube, the exposure, the
    user's own channel label and which shutter was open, keyed by a `Channel`
    number that starts at 2000 rather than 0, and repeated once per acquisition
    setting block. This pairs them by position after de-duplicating the second.

    The composed `name` deliberately omits `BackgroundLUT` and
    `ContrastingMethodName`. Leica writes `Gray` as the background LUT of every
    channel including the fluorescence one, and writes `FREE` as the contrast
    method of every channel, so folding either in puts the same evidence on
    both channels and makes an otherwise clear file undecidable. Both survive
    as their own fields; neither belongs in a name a classifier reads.
    """
    warnings: list[str] = []
    descriptions = list(image_element.iter("ChannelDescription"))

    # De-duplicate WideFieldChannelInfo: the block repeats verbatim once per
    # acquisition setting, and the first occurrence of each distinct Channel
    # number is the one that describes the acquired data.
    widefield: list[dict[str, str]] = []
    seen_channel_ids: set[str] = set()
    for node in image_element.iter("WideFieldChannelInfo"):
        channel_id = str(node.attrib.get("Channel", ""))
        if channel_id in seen_channel_ids:
            continue
        seen_channel_ids.add(channel_id)
        widefield.append(dict(node.attrib))

    if widefield and len(widefield) != len(descriptions):
        warnings.append(
            f"{len(descriptions)} ChannelDescription block(s) and {len(widefield)} "
            "WideFieldChannelInfo block(s); paired them by position as far as they go"
        )

    channels: list[dict[str, Any]] = []
    for index, description in enumerate(descriptions):
        attrib = description.attrib
        info = widefield[index] if index < len(widefield) else {}
        lut = str(attrib.get("LUTName", "") or "").strip()
        cube = str(info.get("FluoCubeName", "") or "").strip()
        user_name = str(info.get("UserDefName", "") or "").strip()
        contrast = str(info.get("ContrastingMethodName", "") or "").strip()

        # Which shutter was open is the mechanism, not a naming convention, and
        # so the strongest role evidence in the file. TL is transmitted light;
        # IL is incident light, which is the fluorescence path.
        shutters = [key for key in ("TL_Shutter", "IL_Shutter") if _leica_float(info.get(key))]
        light_path = None
        if len(shutters) == 1:
            light_path = "TL" if shutters[0] == "TL_Shutter" else "IL"
        elif len(shutters) > 1:
            warnings.append(f"channel {index}: both TL and IL shutters recorded as open")

        resolution = attrib.get("Resolution")
        try:
            bit_depth = int(resolution) if resolution is not None else None
        except ValueError:
            bit_depth = None
            warnings.append(f"channel {index}: Resolution={resolution!r} is not an integer")

        exposure_s = _leica_float(info.get("ExposureTime"))
        parts = [p for p in (user_name, cube, lut, light_path) if p]
        channels.append(
            {
                "index": index,
                "name": " | ".join(parts),
                "lut_name": lut or None,
                "fluo_cube": cube or None,
                "user_name": user_name or None,
                "light_path": light_path,
                "contrasting_method": contrast or None,
                "emission_wavelength_nm": _leica_float(info.get("EmissionWavelength")),
                "exposure_ms": None if exposure_s is None else exposure_s * 1e3,
                "bit_depth": bit_depth,
            }
        )
    if not channels:
        warnings.append("no ChannelDescription blocks; channel count and names are unavailable")
    return channels, warnings


def _leica_optics(image_element: Any) -> tuple[dict[str, Any], list[str]]:
    """Read the objective and magnification block of one series.

    `ObjectiveName` is the objective alone -- `2x/0.14` on this instrument --
    and is not the total magnification: a THUNDER Imager puts a continuous
    zoom body between the objective and the camera. `Magnification` is the
    total the microscope computed, and it is the number to use. `MicZoom`
    records the zoom setting that produced it.
    """
    warnings: list[str] = []
    camera = next((n for n in image_element.iter("ATLCameraSettingDefinition")), None)
    optics: dict[str, Any] = {
        "magnification": None,
        "objective_name": None,
        "numerical_aperture": None,
        "mic_zoom": None,
    }
    if camera is None:
        warnings.append("no ATLCameraSettingDefinition; magnification and objective are unavailable")
    else:
        attrib = camera.attrib
        optics["magnification"] = _leica_float(attrib.get("Magnification"))
        name = str(attrib.get("ObjectiveName", "") or "").strip()
        optics["objective_name"] = name or None
        optics["numerical_aperture"] = _leica_float(attrib.get("NumericalAperture"))
        if optics["magnification"] is None:
            warnings.append("ATLCameraSettingDefinition has no readable Magnification")

    zooms = {
        _leica_float(node.attrib.get("MicZoom"))
        for node in image_element.iter("WideFieldChannelInfo")
        if node.attrib.get("MicZoom") is not None
    }
    zooms.discard(None)
    if len(zooms) == 1:
        optics["mic_zoom"] = zooms.pop()
    elif len(zooms) > 1:
        warnings.append(f"channels disagree on MicZoom: {sorted(zooms)}")
    return optics, warnings


def _dtype_from_bit_depths(bit_depths: list[int | None]) -> tuple[str | None, list[str]]:
    """Name the numpy dtype a series decodes to, from its per-channel bit depths."""
    warnings: list[str] = []
    present = [b for b in bit_depths if b]
    if not present:
        return None, ["no channel bit depth recorded; dtype is unavailable"]
    if len(set(present)) > 1:
        warnings.append(f"channels have different bit depths {sorted(set(present))}; used the widest")
    widest = max(present)
    if widest <= 8:
        return "uint8", warnings
    if widest <= 16:
        return "uint16", warnings
    if widest <= 32:
        return "uint32", warnings
    warnings.append(f"bit depth {widest} is wider than uint32; reported it as uint32")
    return "uint32", warnings


def probe_lif(path: str | Path) -> dict[str, Any]:
    """Enumerate the series in a Leica `.lif`. Never reads pixel data.

    Returns `path`, `reader`, `n_series`, `series` and `warnings`. Each entry
    of `series` carries `series_index`, `name`, `axes`, `shape`, `dtype`,
    `n_channels`, `channel_names`, `channels`, `pixel_size_um`,
    `pixel_size_um_y`, `z_step_um`, `time_interval_s`, `magnification`,
    `objective_name`, `numerical_aperture`, `mic_zoom`, `n_z`, `n_t`,
    `n_mosaic`, `channel_roles` and its own `warnings`.

    `readlif` parses the XML header when it opens the file and holds byte
    offsets for the frames, so enumerating every series touches no pixel
    buffer. On the 336 MB THUNDER file the whole probe runs in about 0.05 s.

    `axes` and `shape` describe the logical layout in slowest-first order with
    size-1 axes squeezed, which is the convention `_io.probe_ome_tiff` reports
    for an OME-TIFF. It describes what the file declares. It is not a promise
    about the array `readlif` hands back from a pixel read, which delivers one
    2D frame per call.

    `pixel_size_um` is the lateral step the microscope recorded, and it is
    trustworthy in a way the Micro-Manager `PixelSizeUm` is not: Leica derives
    it from the field of view of the current zoom rather than from a preset
    that an operator has to remember to change. Use `magnification` and not the
    `4x` in a series name -- on this file those two disagree by 18%.

    Raises OSError when the file cannot be opened or parsed, so a caller that
    catches OSError per file sees a per-file error rather than a traceback.
    """
    lif_path = Path(path)
    lif_file_cls = _load_readlif()
    warnings: list[str] = []
    result: dict[str, Any] = {
        "path": lif_path,
        "reader": "readlif",
        "n_series": 0,
        "series": [],
        "warnings": warnings,
    }

    try:
        handle = lif_file_cls(str(lif_path))
    except (OSError, ValueError, struct.error) as exc:
        raise OSError(f"not a readable Leica .lif: {exc}") from exc
    except Exception as exc:  # readlif raises bare Exception on a bad header
        raise OSError(f"not a readable Leica .lif: {exc}") from exc

    try:
        reader_version = __import__("readlif").__version__
    except Exception:  # pragma: no cover - version metadata is cosmetic
        reader_version = None
    result["reader_version"] = reader_version

    # `image_list` and the XML Element nodes are both in file order, so the
    # index of one is the index of the other. Pairing them by position is what
    # lets the optics block reach the series it belongs to.
    elements = [el for el in handle.xml_root.iter("Element") if el.find("./Data/Image") is not None]
    images = list(handle.get_iter_image())
    result["n_series"] = len(images)
    if len(elements) != len(images):
        warnings.append(
            f"{len(elements)} XML Element node(s) with image data but {len(images)} readable "
            "series; metadata is attached by position and may be misaligned"
        )

    for index, image in enumerate(images):
        series_warnings: list[str] = []
        element = elements[index] if index < len(elements) else None
        image_element = element.find("./Data/Image") if element is not None else None

        name = str(getattr(image, "name", "") or "")
        dims = getattr(image, "dims", None)
        n_z = int(getattr(dims, "z", 1) or 1)
        n_t = int(getattr(dims, "t", 1) or 1)
        n_mosaic = int(getattr(dims, "m", 1) or 1)
        size_y = int(getattr(dims, "y", 0) or 0)
        size_x = int(getattr(dims, "x", 0) or 0)
        n_channels = int(getattr(image, "channels", 0) or 0)

        if image_element is None:
            series_warnings.append("no XML Element for this series; channels and optics are unavailable")
            leica_dims: dict[str, dict[str, Any]] = {}
            channels: list[dict[str, Any]] = []
            optics = {"magnification": None, "objective_name": None,
                      "numerical_aperture": None, "mic_zoom": None}
        else:
            leica_dims, dim_warnings = _leica_dimensions(image_element)
            channels, channel_warnings = _leica_channels(image_element)
            optics, optics_warnings = _leica_optics(image_element)
            series_warnings.extend(dim_warnings + channel_warnings + optics_warnings)

        if channels and n_channels and len(channels) != n_channels:
            series_warnings.append(
                f"{len(channels)} channel description(s) for {n_channels} channel(s) of pixel data"
            )

        # Lateral pixel size: the XML step is the reference, and `readlif`'s
        # `scale` (pixels per micrometre) is the cross-check. They agree here;
        # a disagreement means one of the two readings is wrong and the caller
        # must not draw a scale bar until it knows which.
        pixel_size_um = leica_dims.get(_LEICA_DIM_X, {}).get("step_um")
        pixel_size_um_y = leica_dims.get(_LEICA_DIM_Y, {}).get("step_um")
        scale = getattr(image, "scale", None) or ()
        scale_x = scale[0] if len(scale) > 0 else None
        if scale_x:
            from_scale = 1.0 / float(scale_x)
            if pixel_size_um is None:
                pixel_size_um = from_scale
                series_warnings.append("lateral pixel size came from readlif scale, not the XML")
            elif abs(from_scale - pixel_size_um) > 1e-4 * max(from_scale, pixel_size_um):
                series_warnings.append(
                    f"lateral pixel size disagrees: XML says {pixel_size_um:.6g} um/px, "
                    f"readlif scale implies {from_scale:.6g} um/px"
                )
        elif pixel_size_um is None:
            series_warnings.append("no lateral pixel size in the XML or in readlif scale")

        z_step_um = leica_dims.get(_LEICA_DIM_Z, {}).get("step_um")
        if n_z > 1 and z_step_um is None:
            series_warnings.append(f"{n_z} z planes and no z step in the XML")
        time_dim = leica_dims.get(_LEICA_DIM_T, {})
        time_interval_s = None
        if time_dim.get("raw_length") is not None and n_t > 1:
            span = _leica_float(time_dim.get("raw_length"))
            if span is not None:
                time_interval_s = span / (n_t - 1)

        # Squeeze size-1 axes and order them slowest-first, matching
        # `_io.probe_ome_tiff`. Y and X always survive.
        axis_sizes = [("T", n_t), ("C", n_channels), ("Z", n_z), ("Y", size_y), ("X", size_x)]
        if n_mosaic > 1:
            axis_sizes.insert(0, ("M", n_mosaic))
        axes = "".join(ax for ax, size in axis_sizes if ax in ("Y", "X") or size > 1)
        shape = tuple(size for ax, size in axis_sizes if ax in ("Y", "X") or size > 1)

        bit_depths = [c.get("bit_depth") for c in channels]
        if not bit_depths:
            depth = getattr(image, "bit_depth", None) or ()
            bit_depths = [int(b) for b in depth] if depth else []
        dtype, dtype_warnings = _dtype_from_bit_depths(bit_depths)
        series_warnings.extend(dtype_warnings)

        channel_names = [c["name"] for c in channels]
        roles = classify_channels_generic(channel_names, n_channels or None)
        if not roles["confident"]:
            series_warnings.append(f"channel roles unresolved: {roles['ambiguity']}")
        series_warnings.extend(roles["vocabulary_warnings"])

        result["series"].append(
            {
                "series_index": index,
                "name": name,
                "axes": axes,
                "shape": shape,
                "dtype": dtype,
                "n_channels": n_channels,
                "channel_names": channel_names,
                "channels": channels,
                "pixel_size_um": pixel_size_um,
                "pixel_size_um_y": pixel_size_um_y,
                "z_step_um": z_step_um,
                "time_interval_s": time_interval_s,
                "n_z": n_z,
                "n_t": n_t,
                "n_mosaic": n_mosaic,
                "channel_roles": roles,
                "exposure_ms_per_channel": {
                    c["name"] or f"ch{c['index']}": c["exposure_ms"]
                    for c in channels
                    if c["exposure_ms"] is not None
                },
                "warnings": series_warnings,
                **optics,
            }
        )

    if not result["series"]:
        warnings.append("no readable series in the file")
    return result


# --------------------------------------------------------------------------
# Exported TIFF probe
# --------------------------------------------------------------------------

# Photometric interpretations that mean the stored samples are display colour
# rather than detector counts. RGB and YCBCR carry colour; PALETTE maps an
# index through a colour table. None of the three can be read back as counts.
_DISPLAY_PHOTOMETRICS = {"RGB", "YCBCR", "PALETTE", "CFA", "LINEAR_RAW"}


def probe_edited_tiff(path: str | Path) -> dict[str, Any]:
    """Read the header of one exported TIFF and decide whether it can be measured.

    Returns `path`, `axes`, `shape`, `dtype`, `photometric`,
    `samples_per_pixel`, `bits_per_sample`, `n_pages`, `n_series`,
    `is_imagej`, `is_ome`, `pixel_size_um`, `measurement_safe`,
    `measurement_unsafe_reasons`, `name_says_rgb`, `source_lif`,
    `source_series_name`, `has_roi_overlay` and `warnings`. Never reads pixel
    data.

    `measurement_safe` is the field the driver stage gates on. It is False when
    the header shows any of:

      * a photometric interpretation that stores display colour rather than
        detector counts -- RGB, YCbCr or a palette. The stored samples are
        what a screen should show, after the black and white points the
        operator chose at export.
      * more than one sample per pixel, which is the same finding read from a
        different tag.
      * 8 bits per sample, when the Leica source is 16-bit. The export applied
        a display range and discarded the rest, so a ratio between two such
        images measures the display settings as much as the specimen.

    Every reason that fires is listed, so the driver sees all of them rather
    than the first.

    An RGB photometric does not by itself mean two channels were merged, and
    the header cannot tell you which happened. On the seven exports beside this
    `.lif` none is a merge: each page holds one channel rendered into three
    colour samples, brightfield as R==G==B and the reporter as green alone. The
    reason text says what the header supports and stops there; a stage that
    needs to know which channel a page holds must read pixels.

    The filename is corroboration and never the test. Fiji writes `(RGB)` into
    the name when the operator asked for a colour export, but the operator can
    write colour without that marker and did: on those seven exports, three are
    named `(RGB)` and all seven are RGB. `name_says_rgb` records what the name
    claims and a warning fires when the name and the header disagree.

    Raises OSError when the file cannot be opened, including for a truncated or
    corrupt TIFF: `tifffile.TiffFileError` derives from Exception rather than
    OSError, so a caller catching OSError per file would otherwise see a
    traceback.
    """
    tiff_path = Path(path)
    try:
        return _probe_edited_tiff(tiff_path)
    except (tifffile.TiffFileError, EOFError, struct.error) as exc:
        raise OSError(f"not a readable TIFF: {exc}") from exc


def _probe_edited_tiff(tiff_path: Path) -> dict[str, Any]:
    """Body of `probe_edited_tiff`, without the error translation."""
    warnings: list[str] = []
    unsafe: list[str] = []
    name_match = _LIF_EXPORT_RE.match(tiff_path.stem)
    result: dict[str, Any] = {
        "path": tiff_path,
        "axes": None,
        "shape": None,
        "dtype": None,
        "photometric": None,
        "samples_per_pixel": None,
        "bits_per_sample": None,
        "n_pages": None,
        "n_series": None,
        "is_imagej": None,
        "is_ome": None,
        "pixel_size_um": None,
        "measurement_safe": False,
        "measurement_unsafe_reasons": unsafe,
        "name_says_rgb": bool(_RGB_MARKER_RE.search(tiff_path.name)),
        "source_lif": name_match.group("lif") if name_match else None,
        "source_series_name": name_match.group("series") if name_match else None,
        "has_roi_overlay": False,
        "warnings": warnings,
    }

    # `_multifile=False` keeps a multi-file OME series from opening siblings,
    # for the same reason `_io.probe_ome_tiff` sets it.
    with tifffile.TiffFile(tiff_path, _multifile=False) as tif:
        series = tif.series[0] if tif.series else None
        if series is None:
            raise OSError(f"no readable image series in {tiff_path}")
        page = tif.pages[0]

        result["axes"] = series.axes
        result["shape"] = tuple(int(n) for n in series.shape)
        result["dtype"] = str(series.dtype)
        result["n_pages"] = len(tif.pages)
        result["n_series"] = len(tif.series)
        result["is_imagej"] = bool(tif.is_imagej)
        result["is_ome"] = bool(tif.is_ome)

        photometric = getattr(page, "photometric", None)
        result["photometric"] = getattr(photometric, "name", None) or (
            None if photometric is None else str(photometric)
        )
        samples = getattr(page, "samplesperpixel", None)
        result["samples_per_pixel"] = None if samples is None else int(samples)
        bits = getattr(page, "bitspersample", None)
        result["bits_per_sample"] = None if bits is None else int(bits)

        if len(tif.series) > 1:
            warnings.append(f"{len(tif.series)} series in the file; probed series 0 only")

        # Lateral pixel size, from the resolution tags Fiji carried over. The
        # ImageJ header names the unit; RESUNIT.NONE with `unit: micron` is
        # what Fiji writes for a micrometre calibration, so the ImageJ unit
        # outranks the TIFF ResolutionUnit here.
        result["pixel_size_um"] = _pixel_size_from_tiff(tif, page, warnings)

        imagej = tif.imagej_metadata or {}
        if "ROI" in imagej or "Overlays" in imagej:
            result["has_roi_overlay"] = True
            warnings.append("the export carries a Fiji ROI or overlay; a human drew on this image")
        slices = imagej.get("slices")
        if slices and int(slices) > 1 and result["samples_per_pixel"] not in (None, 1):
            warnings.append(
                f"{slices} ImageJ slices of colour: each page is one channel rendered to 8-bit "
                "colour, so the pages carry both channels but neither carries counts"
            )

    # --- the measurement gate ---
    photometric_name = (result["photometric"] or "").upper()
    if photometric_name in _DISPLAY_PHOTOMETRICS:
        unsafe.append(
            f"photometric interpretation is {photometric_name}: the samples are display colour "
            "after an operator-chosen display range, not detector counts"
        )
    elif not photometric_name:
        unsafe.append("no photometric interpretation in the header; the pixel meaning is unknown")

    if result["samples_per_pixel"] is not None and result["samples_per_pixel"] > 1:
        unsafe.append(
            f"{result['samples_per_pixel']} samples per pixel: the file stores colour, not channels"
        )

    if result["bits_per_sample"] is not None and result["bits_per_sample"] < 16:
        unsafe.append(
            f"{result['bits_per_sample']} bits per sample: the Leica source is 16-bit, so the "
            "export applied a display range and discarded the rest of it"
        )

    result["measurement_safe"] = not unsafe

    # The name is corroboration. Disagreement in either direction is worth a
    # warning, and the header wins.
    header_is_rgb = photometric_name in _DISPLAY_PHOTOMETRICS or (
        result["samples_per_pixel"] or 1
    ) > 1
    if header_is_rgb and not result["name_says_rgb"]:
        warnings.append(
            "the file name does not say (RGB) but the header is a colour composite; "
            "the name is not a reliable guide to what was exported"
        )
    elif result["name_says_rgb"] and not header_is_rgb:
        warnings.append("the file name says (RGB) but the header is not a colour composite")
    return result


def _pixel_size_from_tiff(tif: Any, page: Any, warnings: list[str]) -> float | None:
    """Read a lateral pixel size out of the TIFF resolution tags, in micrometres."""
    tag = page.tags.get("XResolution")
    if tag is None or not tag.value:
        return None
    value = tag.value
    try:
        numerator, denominator = value if isinstance(value, tuple) else (value, 1)
        pixels_per_unit = float(numerator) / float(denominator)
    except (TypeError, ValueError, ZeroDivisionError):
        warnings.append(f"XResolution={value!r} is not a usable rational")
        return None
    if pixels_per_unit <= 0:
        warnings.append(f"XResolution={value!r} is not positive")
        return None

    imagej = tif.imagej_metadata or {}
    unit = str(imagej.get("unit", "") or "").strip().lower()
    if unit in ("micron", "microns", "um", "µm", "micrometer", "micrometre"):
        return 1.0 / pixels_per_unit

    resolution_unit = page.tags.get("ResolutionUnit")
    unit_name = getattr(getattr(resolution_unit, "value", None), "name", None)
    if unit_name == "CENTIMETER":
        return 1e4 / pixels_per_unit
    if unit_name == "INCH":
        return 25400.0 / pixels_per_unit
    warnings.append(
        f"XResolution is {pixels_per_unit:g} px per unit but the unit is unclear "
        f"(ImageJ unit {unit!r}, TIFF ResolutionUnit {unit_name!r}); pixel size not resolved"
    )
    return None


# --------------------------------------------------------------------------
# Dataset discovery
# --------------------------------------------------------------------------


def _scope_from_parts(parts: tuple[str, ...]) -> str | None:
    """Normalise a microscope folder name. `thunder` and `THUNDER` are one scope."""
    for part in reversed(parts):
        lowered = part.lower()
        for alias, canonical in _SCOPE_ALIASES.items():
            if alias in lowered:
                return canonical
    return None


def _date_from_parts(parts: tuple[str, ...]) -> str | None:
    """Find a date in a path and return it as YYYYMMDD."""
    for part in parts:
        match = _DATE_RE.search(part)
        if match:
            return f"{match.group('y')}{match.group('m')}{match.group('d')}"
    return None


def slugify(text: str | None) -> str | None:
    """Lowercase `text` and reduce every run of non-alphanumerics to one `_`.

    `6.3x` becomes `6_3x`, which is not pretty and is stable: the same series
    name always produces the same slug, and the result is safe as a directory
    name on every filesystem the pipeline writes to.
    """
    if text is None:
        return None
    slug = re.sub(r"[^0-9a-z]+", "_", str(text).lower()).strip("_")
    return slug or None


def dataset_id(record: dict[str, Any], construct_slug: str | None = None) -> dict[str, Any]:
    """Build the curated dataset name for one record.

    Returns `dataset_id`, `construct_slug`, `series_slug`, `date` and
    `warnings`. The shape matches what the curated `results/` tree already
    uses, because the output tree mirrors those names:

        <YYYYMMDD>_<construct_slug>_<series_slug>
        20260810_tbxta_embryo3_002_1

    A Micro-Manager record keeps its folder name unchanged. That folder is
    already the curated name, and rebuilding it from parsed fields would risk
    renaming a dataset that downstream outputs already point at.

    A Leica record gets the same shape synthesised from the date, the construct
    slug and a slug of the series name. `construct_slug` is a parameter because
    it comes from the experiment tracker, which is parsed elsewhere. Passing
    None falls back to the `construct_hint` in the series name and records in
    `warnings` that the slug was not resolved -- the id is still usable, and
    the warning is what tells the operator it is provisional.

    When the series slug starts with the construct slug the duplicate prefix
    comes off, so `tbxta` plus `tbxta-mounted-4x` gives
    `20260810_tbxta_mounted_4x` rather than repeating the construct. When the
    whole series name is the construct -- the series named `HS_T3` -- nothing
    is left to strip to, and the series index stands in, giving
    `20260810_hs_t3_series07` rather than `20260810_hs_t3_hs_t3`.

    A Micro-Manager id is not a unique key. The folder name identifies the
    folder, and a folder holding two stage positions holds two fields of view,
    so `Pos0` and `Pos1` of one acquisition return the same id. That is the
    curated name and this keeps it; `discover_datasets` reports the collision
    and the caller pairs the id with `position` when it needs a unique key.
    """
    warnings: list[str] = []
    result: dict[str, Any] = {
        "dataset_id": None,
        "construct_slug": None,
        "series_slug": None,
        "date": record.get("date"),
        "warnings": warnings,
    }

    if record.get("source_kind") == "mm_ometiff":
        folder = record.get("mm_folder_name")
        if folder:
            result["dataset_id"] = folder
            result["construct_slug"] = slugify(record.get("arm"))
            return result
        warnings.append("Micro-Manager record has no folder name; built the id from parsed fields")

    date = record.get("date")
    if not date:
        date = "00000000"
        warnings.append("no date in the path; used 00000000")

    resolved = slugify(construct_slug)
    if resolved is None:
        resolved = slugify(record.get("construct_hint"))
        if resolved is None:
            resolved = "unknown"
            warnings.append(
                "construct slug unresolved: no tracker slug was passed and the series name "
                "carries no construct hint; used 'unknown'"
            )
        else:
            warnings.append(
                f"construct slug unresolved: no tracker slug was passed, so the series-name "
                f"hint {resolved!r} stands in"
            )

    series_slug = slugify(record.get("series_slug_source") or record.get("series_name")) or "series"
    if series_slug.startswith(resolved + "_"):
        series_slug = series_slug[len(resolved) + 1 :]
    elif series_slug == resolved:
        index = record.get("series_index")
        series_slug = "series" if index is None else f"series{int(index):02d}"

    result["construct_slug"] = resolved
    result["series_slug"] = series_slug
    result["date"] = date
    result["dataset_id"] = f"{date}_{resolved}_{series_slug}"
    return result


def find_dataset_id_collisions(ids: list[str | None]) -> dict[str, list[int]]:
    """Return every repeated dataset id and the record positions that produced it.

    Two datasets that resolve to one id would overwrite each other's output.
    `discover_datasets` runs this over its provisional ids; a driver stage that
    resolves real construct slugs must run it again afterwards, because two
    different hints can resolve to the same tracker slug.
    """
    seen: dict[str, list[int]] = {}
    for position, value in enumerate(ids):
        if value is None:
            continue
        seen.setdefault(value, []).append(position)
    return {key: positions for key, positions in seen.items() if len(positions) > 1}


def _mm_records(root: Path) -> list[dict[str, Any]]:
    """Discover the Micro-Manager datasets under `root`, through `_io`."""
    records: list[dict[str, Any]] = []
    for fov in _io.discover_fovs(root):
        tiff = Path(fov["path"])
        parts = tiff.relative_to(root).parts if tiff.is_relative_to(root) else tiff.parts
        warnings = list(fov.get("warnings") or [])
        scope = _scope_from_parts(parts)
        if scope is None:
            warnings.append("no microscope folder in the path; scope unresolved")
        date = fov.get("date") or _date_from_parts(parts)
        if date is None:
            warnings.append("no date in the folder name or the path")

        # The folder name is the curated dataset name and stays unchanged.
        folder_name = tiff.parent.name
        records.append(
            {
                "source_kind": "mm_ometiff",
                "path": tiff,
                "series_index": None,
                "series_name": folder_name,
                "series_slug_source": None,
                "date": date,
                "scope": scope,
                "construct_hint": fov.get("arm"),
                "magnification": None,
                "mm_folder_name": folder_name,
                "arm": fov.get("arm"),
                "embryo": fov.get("embryo"),
                "position": fov.get("position"),
                "metadata_path": fov.get("metadata_path"),
                "warnings": warnings,
            }
        )
    return records


def _lif_records(root: Path) -> list[dict[str, Any]]:
    """Discover one dataset per series in every `.lif` under `root`."""
    records: list[dict[str, Any]] = []
    for lif_path in sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() == ".lif"):
        parts = lif_path.relative_to(root).parts if lif_path.is_relative_to(root) else lif_path.parts
        scope = _scope_from_parts(parts)
        date = _date_from_parts(parts)

        try:
            probe = probe_lif(lif_path)
        except (OSError, ImportError) as exc:
            # One unreadable file must not cost the operator the rest of the
            # manifest, so this becomes a record with the error in it.
            records.append(
                {
                    "source_kind": "lif_series",
                    "path": lif_path,
                    "series_index": None,
                    "series_name": lif_path.stem,
                    "series_slug_source": None,
                    "date": date,
                    "scope": scope,
                    "construct_hint": None,
                    "magnification": None,
                    "warnings": [f"could not read the .lif: {exc}"],
                }
            )
            continue

        for series in probe["series"]:
            parsed = parse_series_name(series["name"])
            warnings = list(probe["warnings"]) + list(series["warnings"]) + list(parsed["warnings"])
            if scope is None:
                warnings.append("no microscope folder in the path; scope unresolved")
            if date is None:
                warnings.append("no date in the path")
            records.append(
                {
                    "source_kind": "lif_series",
                    "path": lif_path,
                    "series_index": series["series_index"],
                    "series_name": series["name"],
                    "series_slug_source": series["name"],
                    "date": date,
                    "scope": scope,
                    "construct_hint": parsed["construct_hint"],
                    "magnification": series["magnification"],
                    "magnification_from_name": parsed["magnification"],
                    "fluorophore_hint": parsed["fluorophore_hint"],
                    "axes": series["axes"],
                    "shape": series["shape"],
                    "dtype": series["dtype"],
                    "n_channels": series["n_channels"],
                    "channel_names": series["channel_names"],
                    "pixel_size_um": series["pixel_size_um"],
                    "z_step_um": series["z_step_um"],
                    "objective_name": series["objective_name"],
                    "bf_channel_index": series["channel_roles"]["bf_index"],
                    "fp_channel_index": series["channel_roles"]["fp_index"],
                    "measurement_safe": True,
                    "warnings": warnings,
                }
            )
    return records


def _edited_records(root: Path) -> list[dict[str, Any]]:
    """Discover one dataset per exported TIFF under `root`.

    A plain `.tif` is an export; an `.ome.tif` is an acquisition and belongs to
    `_io.discover_fovs`. The two sets do not overlap, so no file is counted
    twice.
    """
    records: list[dict[str, Any]] = []
    candidates = sorted(
        p
        for p in root.rglob("*")
        if p.is_file()
        and p.name.lower().endswith((".tif", ".tiff"))
        and not p.name.lower().endswith((".ome.tif", ".ome.tiff"))
    )
    for tiff in candidates:
        parts = tiff.relative_to(root).parts if tiff.is_relative_to(root) else tiff.parts
        scope = _scope_from_parts(parts)
        date = _date_from_parts(parts)
        warnings: list[str] = []

        try:
            probe = probe_edited_tiff(tiff)
        except OSError as exc:
            records.append(
                {
                    "source_kind": "edited_tiff",
                    "path": tiff,
                    "series_index": None,
                    "series_name": tiff.stem,
                    "series_slug_source": None,
                    "date": date,
                    "scope": scope,
                    "construct_hint": None,
                    "magnification": None,
                    "measurement_safe": False,
                    "warnings": [f"could not read the TIFF: {exc}"],
                }
            )
            continue

        # The export name carries the series it came from. When it does not,
        # the provenance is unknown and saying so is the whole point.
        series_name = probe["source_series_name"] or tiff.stem
        if probe["source_series_name"] is None:
            warnings.append(
                "the file name does not carry a '<file>.lif - <series>' prefix, so which "
                "acquisition this came from is unresolved"
            )
        parsed = parse_series_name(series_name)
        warnings.extend(probe["warnings"])
        warnings.extend(parsed["warnings"])
        if scope is None:
            warnings.append("no microscope folder in the path; scope unresolved")
        if date is None:
            warnings.append("no date in the path")
        if not probe["measurement_safe"]:
            warnings.append(
                "not measurement-safe: " + "; ".join(probe["measurement_unsafe_reasons"])
            )

        records.append(
            {
                "source_kind": "edited_tiff",
                "path": tiff,
                "series_index": None,
                "series_name": series_name,
                # Two exports of one series must not collide, so the slug keeps
                # the `(RGB)` marker and the duplicate index that tell them
                # apart. `tbxta-mounted-4x (RGB)` and `tbxta-mounted-4x-1` are
                # different files and get different ids.
                "series_slug_source": series_name,
                "date": date,
                "scope": scope,
                "construct_hint": parsed["construct_hint"],
                "magnification": None,
                "magnification_from_name": parsed["magnification"],
                "fluorophore_hint": parsed["fluorophore_hint"],
                "source_lif": probe["source_lif"],
                "axes": probe["axes"],
                "shape": probe["shape"],
                "dtype": probe["dtype"],
                "photometric": probe["photometric"],
                "samples_per_pixel": probe["samples_per_pixel"],
                "bits_per_sample": probe["bits_per_sample"],
                "n_channels": None,
                "channel_names": [],
                "pixel_size_um": probe["pixel_size_um"],
                "z_step_um": None,
                "bf_channel_index": None,
                "fp_channel_index": None,
                "measurement_safe": probe["measurement_safe"],
                "measurement_unsafe_reasons": probe["measurement_unsafe_reasons"],
                "name_says_rgb": probe["name_says_rgb"],
                "has_roi_overlay": probe["has_roi_overlay"],
                "warnings": warnings,
            }
        )
    return records


def discover_datasets(root: str | Path) -> list[dict[str, Any]]:
    """Walk a raw tree and return one record per dataset, across all three kinds.

    A dataset is one field of view: one Micro-Manager OME-TIFF, one series
    inside a Leica `.lif`, or one exported TIFF. A 20-series `.lif` yields 20
    records.

    Every record carries `source_kind` (`mm_ometiff`, `lif_series` or
    `edited_tiff`), `path`, `series_index`, `series_name`, `date`, `scope`,
    `construct_hint`, `dataset_id_provisional` and `warnings`. Records of the
    Leica and export kinds also carry the geometry and channel fields their
    probe resolved, so a driver stage can build a manifest without a second
    pass over the files.

    `scope` is normalised: the tree holds `thunder/` on one date and
    `THUNDER/` on another, and both come back as `thunder`.

    `dataset_id_provisional` is what `dataset_id` returns with no tracker slug,
    which means the construct half comes from the series name. It is there so
    discovery can check for collisions; a driver stage that resolves real
    construct slugs must call `dataset_id` again with them, and re-run
    `find_dataset_id_collisions`, because two different hints can resolve to
    one tracker slug.

    Raises FileNotFoundError when `root` is not a directory. Per-file errors
    become records with the error in `warnings`, so one unreadable file does
    not cost the operator the rest of the manifest.
    """
    raw_root = Path(root)
    if not raw_root.is_dir():
        raise FileNotFoundError(f"raw root is not a directory: {raw_root}")

    records: list[dict[str, Any]] = []
    records.extend(_mm_records(raw_root))
    records.extend(_lif_records(raw_root))
    records.extend(_edited_records(raw_root))

    for record in records:
        identity = dataset_id(record)
        record["dataset_id_provisional"] = identity["dataset_id"]
        record["warnings"] = list(record.get("warnings") or []) + list(identity["warnings"])

    collisions = find_dataset_id_collisions([r["dataset_id_provisional"] for r in records])
    for value, positions in collisions.items():
        for position in positions:
            others = [records[p]["path"].name for p in positions if p != position]
            records[position]["warnings"].append(
                f"provisional dataset id {value!r} collides with {len(others)} other record(s): "
                + ", ".join(sorted(others))
                + ". The id is not a unique key for these records; pair it with `position` "
                "or `series_index` before naming an output directory."
            )

    records.sort(key=lambda r: (str(r["path"]), r["series_index"] if r["series_index"] is not None else -1))
    logger.info(
        "discovered %d dataset(s) under %s: %d Micro-Manager, %d Leica series, %d export(s)",
        len(records),
        raw_root,
        sum(1 for r in records if r["source_kind"] == "mm_ometiff"),
        sum(1 for r in records if r["source_kind"] == "lif_series"),
        sum(1 for r in records if r["source_kind"] == "edited_tiff"),
    )
    return records
