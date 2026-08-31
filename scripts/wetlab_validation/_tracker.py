#!/usr/bin/env python3
"""Parse the wet-lab `Experiments_tracker.xlsx` into machine-readable records.

The tracker is a lab notebook, not a database. Someone types into it after a
dissection, so the shape drifts between entries. This module reads what is
actually in the cells and reports every place the file is ambiguous, instead of
assuming a schema and producing a clean-looking table that is wrong.

Three public functions:

    parse_tracker(path)           Read the workbook into blocks, rows, constructs.
    parse_count(raw)              Turn one count cell into raw + value + lossy.
    lookup_alias(parsed, hint)    Resolve a Leica series-name hint to a construct.

Two helpers are public because callers want them on their own:

    make_slug(name)               Derive the short slug used in folder names.
    normalise_date(value, year)   Normalise a date cell or a block header to ISO.

Nothing here raises on odd content. Following `_io.py`, every function returns a
dict carrying a `warnings` list, and the caller decides what a warning means. A
parser that aborts on the first strange cell cannot produce the manifest the
operator needs in order to triage the run. The one exception is a missing
`openpyxl`, which is a broken environment rather than odd data; `_load_workbook`
raises `ImportError` with the install command.

Importing this module: `import _tracker` works, unlike `import _io`, because
`_tracker` is not a CPython builtin. Callers still load it by file path for
symmetry with the rest of the pipeline; see `00_curate.py`.


What the file looks like, and what bites you
--------------------------------------------

Four sheets, in two experiments that share one workbook:

    Sheet1        construct inventory: Seq_id, name, concentration, volume.
    2026-06-08    observation block, columns Injected / Survival d1 / survival d2.
    2026-08-10    observation block, columns ... / healthy / n GFP.
    2026-08-12    observation block, different column order, plus total.

`Sheet1` and `2026-06-08` list MHB constructs. `2026-08-10` and `2026-08-12`
list NOTO constructs. They are separate experiments, so a row in one block does
not correspond to a row in another merely because the numbers line up.

1.  The header row is not row 1. It sits at row 1, 2 or 4 depending on the
    sheet, so `_detect_header_row` scores each of the first rows by how many
    recognised header labels it holds and takes the best.

2.  The construct-name column carries no header, and it moves. In `2026-08-10`
    the name is in column 2, which no header labels. In `2026-08-12` the name
    moved to column 3, which the header labels `Injected`. Binding columns by
    header alone therefore files the construct name under `injected` and loses
    the name entirely.

    So the name column is found by content, not by header: `_find_name_column`
    takes the leftmost cell that looks like a construct name. When that column
    carries a count header, the block records
    `header_value_collision:<field>`, drops that count field for the whole
    block, and keeps the name. The arithmetic in `2026-08-12` confirms this
    reading: dead/malformed + healthy + n GFP equals the stated total on all
    four rows, so the count columns mean what their headers say and only the
    name column is displaced.

3.  A count cell is not always a number. Real values seen: `2`, `0`, `0-1`,
    `x`, `x ` with a trailing space, `?`, `-`, and empty. `parse_count` keeps
    the raw string next to a parsed value and sets `lossy` whenever the two are
    not the same thing. `x`, `?` and `-` parse to `None`, never to `0`.
    Reading `x` as `0` would turn "not scored" into "no expression", which is
    the difference between missing data and a negative result.

4.  A column absent from a block is not the same as an empty cell in that
    block. `2026-06-08` has no `n GFP` column at all, so those rows cannot
    speak to expression either way. `count_of` reports `column_absent` for that
    case and `absent` for a cell that exists and is empty.

5.  Free text sits in cells. `best ones died during dechorionation` occupies an
    unheaded column on one row of `2026-08-10`. Unheaded long strings attach to
    their row as `note`; unheaded text on a row with no construct name attaches
    to the block as a note, which is where `3 vials of Tol2` ends up.

6.  Two constructs' names both contain `tbxta`, and two contain `random` across
    the two experiments. `lookup_alias` matches in tiers and refuses to pick
    when a tier holds more than one construct. It also reports the constructs
    that matched in a weaker tier, so a caller cannot act on a unique match
    without seeing the near miss.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

# Canonical count fields, in the order a report should show them.
COUNT_FIELDS: tuple[str, ...] = (
    "injected",
    "survival_d1",
    "survival_d2",
    "dead_malformed",
    "delayed",
    "healthy",
    "n_gfp",
    "total",
)

# Inventory fields, only present on the construct-inventory sheet.
INVENTORY_FIELDS: tuple[str, ...] = (
    "concentration",
    "dilution",
    "stock_concentration_ng_ul",
    "volume_ul",
)

# Header wording -> canonical field. Keys are normalised by `_normalise_header`,
# which lowercases, collapses whitespace and drops punctuation, so
# "dead/malformed" and "Dead / malformed" both arrive as "dead malformed".
_HEADER_SYNONYMS: dict[str, str] = {
    "date collected": "date",
    "date": "date",
    "seq id": "seq_id",
    "seq name": "construct_name",
    "name": "construct_name",
    "injected": "injected",
    "n injected": "injected",
    "survival d1": "survival_d1",
    "survival day 1": "survival_d1",
    "survival d2": "survival_d2",
    "survival day 2": "survival_d2",
    "dead malformed": "dead_malformed",
    "dead or malformed": "dead_malformed",
    "malformed": "dead_malformed",
    "delayed": "delayed",
    "healthy": "healthy",
    "n gfp": "n_gfp",
    "gfp": "n_gfp",
    "n gfp positive": "n_gfp",
    "total": "total",
    "concentration": "concentration",
    "dilution": "dilution",
    "stock concentration ng ul": "stock_concentration_ng_ul",
    "volume ul": "volume_ul",
}

# Non-numeric count cells, and what each one means. The lab uses all four.
# `None` for `value` is deliberate: none of these is a zero.
_SENTINELS: dict[str, tuple[str, str]] = {
    "x": ("not_applicable_or_not_scored", "not scored or not applicable"),
    "?": ("unknown", "recorded as a question mark"),
    "-": ("not_recorded", "recorded as a dash"),
    "na": ("not_applicable_or_not_scored", "recorded as n/a"),
    "n/a": ("not_applicable_or_not_scored", "recorded as n/a"),
}

# A range such as `0-1`, with either a hyphen or an en dash.
_RANGE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)$")

# Plasmid-map and vector boilerplate. These tokens appear in every construct
# name in a block, so they carry no identity and a slug drops them.
_BOILERPLATE_TOKENS: frozenset[str] = frozenset(
    {
        "attb",
        "gb",
        "ism",
        "mneongreen",
        "neongreen",
        "gfp",
        "egfp",
        "noto",
        "tol2",
        "v",
        "v1",
        "v2",
        "v3",
        "seq",
        "plasmid",
        "construct",
    }
)

# Slugs that are already in use on disk, under
# .../agenticCRE-validation/raw/<YYYYMMDD>_<slug>_<embryo>_...
# The filesystem is the authority for these two: a folder name is a fact, and a
# derived slug is a guess. `make_slug` reproduces both independently, which is
# the check that the derivation rule matches what the imaging operator typed.
PINNED_SLUGS: dict[str, str] = {
    "1_55_attb_1tbxta_mneongreen_tol2_v2": "tbxta",
    "9_noto_v2_ism_random_seed_42_mneongreen_tol2_v2": "randomseed",
}

# Wild-type / negative-control evidence in a construct name. `EKW` is the
# wild-type strain; `#077` is a tank number, not a construct.
_NEG_CONTROL_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bekw\b", "names the EKW wild-type strain"),
    (r"\bwt\b", "labelled WT"),
    (r"wild[\s_-]?type", "labelled wild type"),
    (r"\buninjected\b", "labelled uninjected"),
)
# Tokens that mark a name as a real construct, which vetoes the wild-type read.
_CONSTRUCT_EVIDENCE_RE = re.compile(
    r"attb|tol2|mneongreen|neongreen|gfp|_v\d|ism|chr\d+|promoter|peak\d", re.IGNORECASE
)

# A leading index in a construct name, e.g. the `1_55_` in `1_55_attB_1tbxta`
# or the `9_` in `9_NOTO_v2_...`. A four-digit number in the range of a year is
# not an index: the Tol2 prep is named `2026_06_02 C1 88x20`, a date, and
# reading `2026` as its well index would be wrong.
_NAME_INDEX_RE = re.compile(r"^(?!(?:19|20)\d{2}_)(\d+)(?:_(\d+))?_")

# A number the lab marked with `#` is a tank or line number and identifies the
# clutch, so a slug keeps it. `EKW #077` must not reduce to `ekw`.
_HASH_NUMBER_RE = re.compile(r"#\s*(\d+)")

# Slug length cap. Long enough to stay distinctive, short enough for a folder.
_MAX_SLUG_LEN = 18


# --------------------------------------------------------------------------
# Small text helpers
# --------------------------------------------------------------------------


def _normalise_header(value: Any) -> str:
    """Fold a header cell to the form used as a `_HEADER_SYNONYMS` key."""
    if value is None:
        return ""
    text = str(value).replace("(", " ").replace(")", " ")
    text = re.sub(r"[^0-9a-zA-Z]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def normalise_token(value: Any) -> str:
    """Fold text to lowercase alphanumerics, for alias and key comparison."""
    if value is None:
        return ""
    return re.sub(r"[^0-9a-z]+", "", str(value).lower())


def _cell_text(value: Any) -> str:
    """Render a cell the way the person who typed it would recognise it.

    openpyxl returns whole numbers as floats, so a typed `2` arrives as `2.0`.
    Showing `2.0` in a `*_raw` column would misreport what the sheet says.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (dt.datetime, dt.date)):
        return value.date().isoformat() if isinstance(value, dt.datetime) else value.isoformat()
    return str(value).strip()


def strip_gb_suffix(name: str) -> str:
    """Drop a trailing `.gb`.

    The same construct appears as `..._tol2_v2.gb` in one block and
    `..._tol2_v2` in the next. Without this they read as two constructs.
    """
    text = name.strip()
    return text[:-3] if text.lower().endswith(".gb") else text


def construct_key(name: str) -> str:
    """Stable identity for a construct name, across `.gb` and case drift."""
    return re.sub(r"[^0-9a-z]+", "_", strip_gb_suffix(name).lower()).strip("_")


# --------------------------------------------------------------------------
# Count parsing
# --------------------------------------------------------------------------


def parse_count(raw: Any, *, field: str | None = None) -> dict[str, Any]:
    """Read one count cell honestly.

    Returns a dict with, always:

        raw             the cell as the lab typed it, whitespace stripped
        raw_type        number | string | empty
        value           float, or None when no number is defensible
        lossy           True when `value` does not carry all of `raw`
        interpretation  exact | absent | range | one of the `_SENTINELS` codes
                        | unparsed
        warnings        list

    and, for a range only, `value_low` and `value_high`.

    `lossy` is the flag a caller must respect. `x` and `?` and `-` all yield
    `value is None` with `lossy` True, so they can never be mistaken for a
    recorded zero. `0-1` yields the midpoint 0.5 with the endpoints kept
    alongside, which is usable for ranking and visibly not a measurement.
    """
    result: dict[str, Any] = {
        "raw": _cell_text(raw),
        "raw_type": "empty",
        "value": None,
        "lossy": False,
        "interpretation": "absent",
        "warnings": [],
    }

    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        return result

    if isinstance(raw, bool):
        result["raw_type"] = "string"
        result["interpretation"] = "unparsed"
        result["lossy"] = True
        result["warnings"].append(f"{field or 'count'}: boolean cell {raw!r} is not a count")
        return result

    if isinstance(raw, (int, float)):
        result["raw_type"] = "number"
        result["value"] = float(raw)
        result["interpretation"] = "exact"
        return result

    text = str(raw).strip()
    result["raw_type"] = "string"
    folded = text.lower()

    if folded in _SENTINELS:
        code, reason = _SENTINELS[folded]
        result["interpretation"] = code
        result["lossy"] = True
        result["warnings"].append(
            f"{field or 'count'}: {text!r} means {reason}; no number recorded"
        )
        return result

    match = _RANGE_RE.match(text)
    if match is not None:
        low, high = float(match.group(1)), float(match.group(2))
        result["value"] = (low + high) / 2.0
        result["value_low"] = low
        result["value_high"] = high
        result["interpretation"] = "range"
        result["lossy"] = True
        result["warnings"].append(
            f"{field or 'count'}: {text!r} is a range; value is the midpoint of {low:g}-{high:g}"
        )
        return result

    try:
        result["value"] = float(text.replace(",", ""))
        result["interpretation"] = "exact"
        return result
    except ValueError:
        pass

    result["interpretation"] = "unparsed"
    result["lossy"] = True
    result["warnings"].append(f"{field or 'count'}: cannot read {text!r} as a count")
    return result


def count_of(row: dict[str, Any], field: str) -> dict[str, Any]:
    """Return `row`'s parsed count for `field`.

    A field the block never had is `column_absent`, which is not the same as an
    empty cell in a column that exists. `2026-06-08` has no `n GFP` column, so
    its rows are silent about expression rather than negative about it.
    """
    counts = row.get("counts", {})
    if field in counts:
        return counts[field]
    return {
        "raw": "",
        "raw_type": "empty",
        "value": None,
        "lossy": False,
        "interpretation": "column_absent",
        "warnings": [],
    }


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_ISO_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DAY_MONTH_RE = re.compile(r"^(\d{1,2})[-\s]([A-Za-z]{3,9})\.?$")
_MONTH_DAY_RE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?$")


def normalise_date(value: Any, *, fallback_year: int | None = None) -> dict[str, Any]:
    """Normalise a date cell to ISO `YYYY-MM-DD`.

    The lab writes the same date as a real Excel date, as `10-Aug`, and as
    `8/12`. The short forms carry no year, so the year comes from
    `fallback_year`, which the caller takes from the block header. Inventing a
    year from today's clock would silently date a row to the wrong season when
    the tracker is read next January.

    Returns `date`, `date_raw`, `date_source` and `warnings`.
    """
    result: dict[str, Any] = {
        "date": None,
        "date_raw": _cell_text(value),
        "date_source": None,
        "warnings": [],
    }
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return result

    if isinstance(value, dt.datetime):
        result["date"] = value.date().isoformat()
        result["date_source"] = "cell_datetime"
        return result
    if isinstance(value, dt.date):
        result["date"] = value.isoformat()
        result["date_source"] = "cell_date"
        return result

    text = str(value).strip()

    match = _ISO_RE.match(text)
    if match is not None:
        year, month, day = (int(g) for g in match.groups())
        result["date"] = f"{year:04d}-{month:02d}-{day:02d}"
        result["date_source"] = "cell_iso"
        return result

    match = _DAY_MONTH_RE.match(text)
    if match is not None:
        month = _MONTHS.get(match.group(2)[:3].lower())
        if month is not None:
            if fallback_year is None:
                result["warnings"].append(
                    f"date {text!r} carries no year and no block year is available"
                )
                return result
            result["date"] = f"{fallback_year:04d}-{month:02d}-{int(match.group(1)):02d}"
            result["date_source"] = "cell_day_month_plus_block_year"
            return result

    match = _MONTH_DAY_RE.match(text)
    if match is not None:
        month, day, year_text = int(match.group(1)), int(match.group(2)), match.group(3)
        if year_text is not None:
            year = int(year_text)
            year += 2000 if year < 100 else 0
            source = "cell_month_day_year"
        elif fallback_year is not None:
            year, source = fallback_year, "cell_month_day_plus_block_year"
        else:
            result["warnings"].append(
                f"date {text!r} carries no year and no block year is available"
            )
            return result
        result["date"] = f"{year:04d}-{month:02d}-{day:02d}"
        result["date_source"] = source
        return result

    result["warnings"].append(f"cannot read {text!r} as a date")
    return result


def _block_date_from_name(sheet_name: str) -> dict[str, Any]:
    """Read a sheet name such as `2026-08-10` as the block's date."""
    parsed = normalise_date(sheet_name.strip())
    if parsed["date"] is not None:
        parsed["date_source"] = "sheet_name"
        parsed["warnings"] = []
    else:
        parsed["warnings"] = []
    return parsed


# --------------------------------------------------------------------------
# Slugs, tokens, aliases
# --------------------------------------------------------------------------


def construct_tokens(name: str) -> list[str]:
    """Split a construct name into the tokens that carry identity.

    Drops the leading index, the vector boilerplate, and bare numbers. What is
    left is what distinguishes this construct from its neighbours in the block.
    """
    body = strip_gb_suffix(name)
    body = _NAME_INDEX_RE.sub("", body)
    raw_tokens = [tok for tok in re.split(r"[^0-9A-Za-z]+", body) if tok]
    hash_numbers = {match.lstrip("0") or "0" for match in _HASH_NUMBER_RE.findall(body)}

    tokens: list[str] = []
    for token in raw_tokens:
        folded = token.lower()
        if folded in _BOILERPLATE_TOKENS:
            continue
        if folded.isdigit():
            # A `#`-marked number names the clutch, so it stays.
            if (folded.lstrip("0") or "0") in hash_numbers:
                tokens.append(folded)
            continue
        # `1tbxta` is `tbxta` with a stray well index glued to the front.
        stripped = re.sub(r"^\d+(?=[a-z])", "", folded)
        if stripped and stripped not in _BOILERPLATE_TOKENS:
            tokens.append(stripped)
    return tokens


def make_slug(name: str) -> dict[str, Any]:
    """Derive the short slug that names this construct's imaging folders.

    The imaging tree is `<YYYYMMDD>_<construct_slug>_<series_slug>`, so the slug
    has to be stable and short. Two slugs already exist on disk and are treated
    as authoritative; the derivation runs anyway and `agrees_with_pin` records
    whether it reproduced them. Both currently agree, which is the evidence that
    a slug derived for a new construct follows the same rule the operator used.

    Returns `slug`, `slug_source` (`pinned` | `derived`), `slug_confirmed`,
    `tokens`, `agrees_with_pin` and `warnings`.
    """
    tokens = construct_tokens(name)
    derived = normalise_token("".join(tokens))
    warnings: list[str] = []

    if not derived:
        derived = normalise_token(strip_gb_suffix(name)) or "unnamed"
        warnings.append(
            f"{name!r} has no distinctive token after boilerplate removal; "
            f"slug falls back to the whole name"
        )
    truncated = derived[:_MAX_SLUG_LEN]
    if truncated != derived:
        warnings.append(f"slug for {name!r} truncated to {_MAX_SLUG_LEN} characters")

    pin_key = re.sub(r"[^0-9a-z]+", "_", strip_gb_suffix(name).lower()).strip("_")
    pinned = PINNED_SLUGS.get(pin_key)

    if pinned is not None:
        agrees = truncated == pinned
        if not agrees:
            warnings.append(
                f"derived slug {truncated!r} disagrees with the on-disk slug "
                f"{pinned!r} for {name!r}; the on-disk name wins"
            )
        return {
            "slug": pinned,
            "slug_source": "pinned",
            "slug_confirmed": True,
            "tokens": tokens,
            "agrees_with_pin": agrees,
            "warnings": warnings,
        }

    return {
        "slug": truncated,
        "slug_source": "derived",
        "slug_confirmed": False,
        "tokens": tokens,
        "agrees_with_pin": None,
        "warnings": warnings,
    }


def build_aliases(name: str, slug: str, tokens: list[str]) -> list[str]:
    """Every string a Leica series name might use for this construct.

    A series is named by hand at the microscope, so the hint is a fragment:
    `c02` for `NOTO16_C02`, `HS_T3` for `3_56_attB_Hs_T3_tbxta`. Aliases are the
    slug, the full name, each distinctive token, and each run of adjacent
    tokens, all folded to lowercase alphanumerics so `HS_T3` and `hst3` agree.
    """
    aliases = {slug, normalise_token(name), normalise_token(strip_gb_suffix(name))}
    aliases.update(normalise_token(token) for token in tokens)
    for size in (2, 3):
        for start in range(len(tokens) - size + 1):
            aliases.add(normalise_token("".join(tokens[start : start + size])))
    return sorted(alias for alias in aliases if alias)


# --------------------------------------------------------------------------
# Role
# --------------------------------------------------------------------------


def classify_role(name: str, seq_id_raw: str = "") -> dict[str, Any]:
    """Say what the tracker supports about this row's role, and nothing more.

    Only two roles are decidable from the file. A wild-type row is a negative
    control, and the transposase prep is a reagent. Whether a construct is the
    design under test or the positive control is not written anywhere in this
    workbook, so those rows come back `unconfirmed` with both candidates listed,
    for a human to settle in the override file.

    Returns `role`, `role_source`, `role_confirmed`, `role_candidates`,
    `role_reason`.
    """
    folded = f" {name.lower()} "

    if not _CONSTRUCT_EVIDENCE_RE.search(name):
        for pattern, reason in _NEG_CONTROL_PATTERNS:
            if re.search(pattern, folded):
                return {
                    "role": "negative_control",
                    "role_source": "tracker_name_pattern",
                    "role_confirmed": True,
                    "role_candidates": ["negative_control"],
                    "role_reason": (
                        f"{reason}, and the name carries no plasmid, vector or "
                        f"reporter token, so it is an uninjected wild-type clutch"
                    ),
                }

    if normalise_token(seq_id_raw) == "tol2":
        return {
            "role": "reagent",
            "role_source": "tracker_seq_id",
            "role_confirmed": True,
            "role_candidates": ["reagent"],
            "role_reason": (
                "Seq_id is Tol2, the transposase prep co-injected with every "
                "construct; it is not itself a CRE construct"
            ),
        }

    return {
        "role": "unconfirmed",
        "role_source": "tracker_silent",
        "role_confirmed": False,
        "role_candidates": ["design", "positive_control"],
        "role_reason": (
            "the tracker records the construct name and counts but never says "
            "which construct is the positive control; a human must confirm"
        ),
    }


# --------------------------------------------------------------------------
# Sheet reading
# --------------------------------------------------------------------------


def _load_workbook(path: Path) -> Any:
    """Open the workbook, or explain exactly how to get `openpyxl`."""
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise ImportError(
            "openpyxl is required to read the tracker and is not in this "
            "environment. Install it beside the environment rather than into "
            "it:\n"
            "  pip install --target=/hpc/scratch/group.data.science/"
            "yang-joon.kim/agenticCRE-validation-pylibs --no-deps openpyxl\n"
            "then add that directory to PYTHONPATH."
        ) from exc
    return openpyxl.load_workbook(path, data_only=True, read_only=False)


def _sheet_grid(worksheet: Any) -> list[list[Any]]:
    """Read a worksheet into a 0-indexed list of rows of cell values."""
    grid: list[list[Any]] = []
    for row in worksheet.iter_rows(values_only=True):
        grid.append(list(row))
    return grid


def _detect_header_row(grid: list[list[Any]], search_rows: int = 8) -> tuple[int | None, int]:
    """Find the header row by scoring recognised labels, not by position.

    The header sits at row 1, 2 or 4 depending on the sheet. Returns a 0-indexed
    row number and the number of labels matched.
    """
    best_index: int | None = None
    best_score = 0
    for index, row in enumerate(grid[:search_rows]):
        score = sum(
            1 for cell in row if _normalise_header(cell) in _HEADER_SYNONYMS
        )
        if score > best_score:
            best_index, best_score = index, score
    return best_index, best_score


def _bind_columns(header_row: list[Any]) -> tuple[dict[str, dict[str, Any]], list[int], list[str]]:
    """Map canonical field -> column for one header row.

    Returns the binding, the 0-indexed columns that carry no recognised header,
    and warnings for a label used twice.
    """
    binding: dict[str, dict[str, Any]] = {}
    unlabelled: list[int] = []
    warnings: list[str] = []

    for index, cell in enumerate(header_row):
        label = _normalise_header(cell)
        if not label:
            unlabelled.append(index)
            continue
        field = _HEADER_SYNONYMS.get(label)
        if field is None:
            unlabelled.append(index)
            warnings.append(f"unrecognised header {str(cell).strip()!r} in column {index + 1}")
            continue
        if field in binding:
            warnings.append(
                f"header {str(cell).strip()!r} repeats field {field!r}; "
                f"keeping column {binding[field]['column']}"
            )
            continue
        binding[field] = {"column": index, "header": str(cell).strip()}
    return binding, unlabelled, warnings


def _looks_like_construct_name(value: Any) -> bool:
    """True when a cell reads as a construct or clutch name.

    Sentinels (`x`, `-`, `?`), numbers, ranges and dates must all fail this, or
    the name column detection latches onto a count.
    """
    if not isinstance(value, str):
        return False
    text = value.strip()
    if len(text) < 3:
        return False
    if text.lower() in _SENTINELS or _RANGE_RE.match(text):
        return False
    if _normalise_header(text) in _HEADER_SYNONYMS:
        return False
    if len(re.findall(r"[A-Za-z]", text)) < 2:
        return False
    try:
        float(text.replace(",", ""))
        return False
    except ValueError:
        pass
    return normalise_date(text)["date"] is None


def _find_name_column(
    grid: list[list[Any]], data_start: int, date_column: int | None
) -> tuple[int | None, int]:
    """Find the construct-name column by content.

    The name column has no header of its own and moves between blocks, so
    header binding cannot find it. Scores every column by how many data rows
    hold a construct-like string and takes the leftmost best column. Returns the
    0-indexed column and its score.
    """
    width = max((len(row) for row in grid[data_start:]), default=0)
    best_column: int | None = None
    best_score = 0
    for column in range(width):
        if column == date_column:
            continue
        score = sum(
            1
            for row in grid[data_start:]
            if column < len(row) and _looks_like_construct_name(row[column])
        )
        if score > best_score:
            best_column, best_score = column, score
    return best_column, best_score


def _parse_block(sheet_name: str, grid: list[list[Any]]) -> dict[str, Any]:
    """Parse one sheet into a block record."""
    block: dict[str, Any] = {
        "block_id": sheet_name,
        "sheet": sheet_name,
        "kind": "unknown",
        "date": None,
        "date_source": None,
        "header_row": None,
        "header_labels": {},
        "columns": {},
        "name_column": None,
        "rows": [],
        "notes": [],
        "warnings": [],
    }

    block_date = _block_date_from_name(sheet_name)
    block["date"] = block_date["date"]
    block["date_source"] = block_date["date_source"]
    fallback_year = int(block_date["date"][:4]) if block_date["date"] else None

    header_index, header_score = _detect_header_row(grid)
    if header_index is None or header_score == 0:
        block["warnings"].append(
            f"no header row found in the first rows of sheet {sheet_name!r}; "
            f"no rows parsed"
        )
        return block

    binding, unlabelled, bind_warnings = _bind_columns(grid[header_index])
    block["header_row"] = header_index + 1
    block["warnings"].extend(bind_warnings)
    block["header_labels"] = {
        field: info["header"] for field, info in sorted(binding.items())
    }

    date_column = binding.get("date", {}).get("column")
    data_start = header_index + 1

    # Bind the name column by content first, then reconcile with the header.
    name_column = binding.get("construct_name", {}).get("column")
    name_source = "header"
    detected_column, detected_score = _find_name_column(grid, data_start, date_column)
    if name_column is None:
        name_column = detected_column
        name_source = "content_detection"
    elif detected_column is not None and detected_column != name_column and detected_score > 0:
        block["warnings"].append(
            f"header binds the construct name to column {name_column + 1} but "
            f"column {detected_column + 1} holds {detected_score} construct-like "
            f"value(s); keeping the header binding"
        )

    if name_column is None:
        block["warnings"].append(
            f"no construct-name column found in sheet {sheet_name!r}; no rows parsed"
        )
        return block

    # The collision: the name column may carry a count header. Keep the name,
    # and drop that count field for the whole block rather than filing names
    # under it.
    collided_field: str | None = None
    for field, info in list(binding.items()):
        if info["column"] == name_column and field not in ("construct_name", "seq_id"):
            collided_field = field
            del binding[field]
            block["warnings"].append(
                f"header_value_collision:{field} -- column {name_column + 1} is "
                f"headed {info['header']!r} but holds the construct name; "
                f"treating it as the name and recording no {field!r} for this block"
            )
            break

    block["columns"] = {
        field: dict(info, header_row=header_index + 1) for field, info in sorted(binding.items())
    }
    block["name_column"] = {
        "column": name_column + 1,
        "source": name_source,
        "header": str(grid[header_index][name_column]).strip()
        if name_column < len(grid[header_index]) and grid[header_index][name_column] is not None
        else None,
        "collided_count_field": collided_field,
    }

    present_counts = [field for field in COUNT_FIELDS if field in binding]
    present_inventory = [field for field in INVENTORY_FIELDS if field in binding]
    block["kind"] = "construct_inventory" if present_inventory and not present_counts else "observation"
    block["count_fields"] = present_counts
    block["inventory_fields"] = present_inventory

    bound_columns = {info["column"] for info in binding.values()} | {name_column}

    for offset, row in enumerate(grid[data_start:]):
        excel_row = data_start + offset + 1
        if all(cell is None or str(cell).strip() == "" for cell in row):
            continue

        name_value = row[name_column] if name_column < len(row) else None
        name_text = _cell_text(name_value)

        # Free text on a row with no construct name belongs to the block.
        if not name_text:
            for column, cell in enumerate(row):
                text = _cell_text(cell)
                if text and (len(text) > 6 or column not in bound_columns):
                    block["notes"].append(
                        {"excel_row": excel_row, "column": column + 1, "text": text}
                    )
            continue

        record = _parse_row(
            block=block,
            row=row,
            excel_row=excel_row,
            binding=binding,
            name_text=name_text,
            bound_columns=bound_columns,
            fallback_year=fallback_year,
        )
        block["rows"].append(record)

    _add_block_observations(block)
    return block


def _parse_row(
    *,
    block: dict[str, Any],
    row: list[Any],
    excel_row: int,
    binding: dict[str, dict[str, Any]],
    name_text: str,
    bound_columns: set[int],
    fallback_year: int | None,
) -> dict[str, Any]:
    """Parse one data row of a block."""
    warnings: list[str] = []

    def cell(field: str) -> Any:
        info = binding.get(field)
        if info is None:
            return None
        column = info["column"]
        return row[column] if column < len(row) else None

    # Date: the cell when there is one, otherwise the block header.
    date_parsed = normalise_date(cell("date"), fallback_year=fallback_year)
    warnings.extend(date_parsed["warnings"])
    if date_parsed["date"] is None:
        date_value, date_source = block["date"], "block_header" if block["date"] else None
    else:
        date_value, date_source = date_parsed["date"], date_parsed["date_source"]
        if block["date"] and date_value != block["date"]:
            warnings.append(
                f"row date {date_value} differs from the block date {block['date']}"
            )

    seq_id_raw = _cell_text(cell("seq_id"))
    counts = {
        field: parse_count(cell(field), field=field)
        for field in COUNT_FIELDS
        if field in binding
    }
    for parsed in counts.values():
        warnings.extend(parsed["warnings"])

    inventory = {
        field: parse_count(cell(field), field=field)
        for field in INVENTORY_FIELDS
        if field in binding
    }

    slug_info = make_slug(name_text)
    warnings.extend(slug_info["warnings"])
    role_info = classify_role(name_text, seq_id_raw)

    index_match = _NAME_INDEX_RE.match(strip_gb_suffix(name_text))
    name_index = index_match.group(1) if index_match else ""

    # Unheaded, unbound text on this row is a lab note.
    notes: list[str] = []
    for column, value in enumerate(row):
        if column in bound_columns:
            continue
        text = _cell_text(value)
        if text and len(re.findall(r"[A-Za-z]", text)) >= 3:
            notes.append(text)

    return {
        "block_id": block["block_id"],
        "sheet": block["sheet"],
        "block_kind": block["kind"],
        "excel_row": excel_row,
        "date": date_value,
        "date_raw": date_parsed["date_raw"],
        "date_source": date_source,
        "seq_id": seq_id_raw,
        "name_index": name_index,
        "construct_name_raw": name_text,
        "construct_name": strip_gb_suffix(name_text),
        "construct_key": construct_key(name_text),
        "construct_slug": slug_info["slug"],
        "slug_source": slug_info["slug_source"],
        "slug_confirmed": slug_info["slug_confirmed"],
        "tokens": slug_info["tokens"],
        "counts": counts,
        "inventory": inventory,
        "note": "; ".join(notes),
        "warnings": warnings,
        **{key: role_info[key] for key in role_info},
    }


def _add_block_observations(block: dict[str, Any]) -> None:
    """Record block-level readings that only make sense across rows.

    Two are worth stating. A block whose every scored row has zero survivors is
    a failed experiment, and a block with no `n GFP` column cannot speak to
    expression at all.
    """
    rows = block["rows"]
    if not rows:
        return

    if block["kind"] == "observation" and "n_gfp" not in block.get("count_fields", []):
        block["warnings"].append(
            "no 'n GFP' column in this block, so no row here reports expression "
            "either way; these rows are silent, not negative"
        )

    survival = [count_of(row, "survival_d2") for row in rows]
    scored = [item for item in survival if item["value"] is not None]
    if scored and all(item["value"] == 0 for item in scored):
        block["warnings"].append(
            f"survival d2 is 0 for all {len(scored)} scored row(s); this block "
            f"looks like a clutch that died before scoring"
        )

    # A column that exists but was never filled reads as data until you look.
    for field in block.get("count_fields", []):
        parsed = [count_of(row, field) for row in rows]
        if any(item["value"] is not None for item in parsed):
            continue
        header = block["columns"].get(field, {}).get("header", field)
        block["warnings"].append(
            f"column {header!r} exists in this block but holds no number on any "
            f"of its {len(rows)} row(s); it was not recorded"
        )


# --------------------------------------------------------------------------
# Constructs
# --------------------------------------------------------------------------


def _collect_constructs(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fold rows into one record per construct, keyed across blocks."""
    constructs: dict[str, dict[str, Any]] = {}

    for block in blocks:
        for row in block["rows"]:
            key = row["construct_key"]
            entry = constructs.get(key)
            if entry is None:
                entry = {
                    "construct_key": key,
                    "construct_name": row["construct_name"],
                    "name_variants": [],
                    "construct_slug": row["construct_slug"],
                    "slug_source": row["slug_source"],
                    "slug_confirmed": row["slug_confirmed"],
                    "tokens": row["tokens"],
                    "aliases": build_aliases(
                        row["construct_name"], row["construct_slug"], row["tokens"]
                    ),
                    "role": row["role"],
                    "role_source": row["role_source"],
                    "role_confirmed": row["role_confirmed"],
                    "role_candidates": row["role_candidates"],
                    "role_reason": row["role_reason"],
                    "seq_ids": [],
                    "name_indices": [],
                    "blocks": [],
                    "dates": [],
                    "warnings": [],
                }
                constructs[key] = entry

            if row["construct_name_raw"] not in entry["name_variants"]:
                entry["name_variants"].append(row["construct_name_raw"])
            if row["seq_id"] and row["seq_id"] not in entry["seq_ids"]:
                entry["seq_ids"].append(row["seq_id"])
            if row["name_index"] and row["name_index"] not in entry["name_indices"]:
                entry["name_indices"].append(row["name_index"])
            if row["block_id"] not in entry["blocks"]:
                entry["blocks"].append(row["block_id"])
            if row["date"] and row["date"] not in entry["dates"]:
                entry["dates"].append(row["date"])

    return [constructs[key] for key in sorted(constructs)]


def _cross_check_constructs(constructs: list[dict[str, Any]]) -> list[str]:
    """Warn about identity hazards across the whole workbook."""
    warnings: list[str] = []

    by_slug: dict[str, list[str]] = {}
    for entry in constructs:
        by_slug.setdefault(entry["construct_slug"], []).append(entry["construct_key"])
    for slug, keys in sorted(by_slug.items()):
        if len(keys) > 1:
            warnings.append(
                f"slug {slug!r} is not unique; it covers {len(keys)} constructs: "
                + ", ".join(sorted(keys))
            )

    # A token shared by two constructs is a hint that cannot resolve on its own.
    token_owners: dict[str, list[str]] = {}
    for entry in constructs:
        for token in set(entry["tokens"]):
            token_owners.setdefault(token, []).append(entry["construct_slug"])
    for token, owners in sorted(token_owners.items()):
        if len(owners) > 1:
            warnings.append(
                f"token {token!r} appears in {len(owners)} constructs "
                f"({', '.join(sorted(owners))}); a series-name hint of {token!r} "
                f"alone cannot identify one"
            )

    derived = [entry["construct_slug"] for entry in constructs if entry["slug_source"] != "pinned"]
    if derived:
        warnings.append(
            f"{len(derived)} of {len(constructs)} slugs are derived rather than "
            f"observed on disk, so no imaging folder confirms them yet: "
            + ", ".join(sorted(derived))
        )
    pinned = [entry for entry in constructs if entry["slug_source"] == "pinned"]
    disagreeing = [
        entry["construct_slug"]
        for entry in pinned
        if make_slug(entry["construct_name"])["agrees_with_pin"] is False
    ]
    if pinned and not disagreeing:
        warnings.append(
            f"the slug rule reproduces all {len(pinned)} slug(s) already on disk "
            f"({', '.join(sorted(entry['construct_slug'] for entry in pinned))}), "
            f"which is the evidence that a derived slug follows the same rule"
        )
    return warnings


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------


def parse_tracker(path: str | Path) -> dict[str, Any]:
    """Parse the tracker workbook.

    Returns a dict with:

        path        the file read
        blocks      one record per sheet, each with the columns detected, the
                    rows extracted, its notes and its warnings
        rows        every row from every block, flattened, in sheet order
        constructs  one record per construct, with slug, aliases and role
        warnings    workbook-level warnings

    A sheet that cannot be parsed still appears in `blocks`, with empty `rows`
    and a warning saying why. Nothing here raises on odd content.
    """
    path = Path(path)
    result: dict[str, Any] = {
        "path": str(path),
        "blocks": [],
        "rows": [],
        "constructs": [],
        "warnings": [],
    }

    if not path.exists():
        result["warnings"].append(f"tracker not found at {path}")
        return result

    workbook = _load_workbook(path)
    logger.info("tracker %s has %d sheet(s): %s", path.name, len(workbook.sheetnames), workbook.sheetnames)

    for worksheet in workbook.worksheets:
        grid = _sheet_grid(worksheet)
        block = _parse_block(worksheet.title, grid)
        logger.info(
            "block %s: kind=%s header_row=%s rows=%d warnings=%d",
            block["block_id"], block["kind"], block["header_row"],
            len(block["rows"]), len(block["warnings"]),
        )
        result["blocks"].append(block)
        result["rows"].extend(block["rows"])

    result["constructs"] = _collect_constructs(result["blocks"])
    result["warnings"].extend(_cross_check_constructs(result["constructs"]))

    if not result["rows"]:
        result["warnings"].append("no rows parsed from any sheet")
    return result


# --------------------------------------------------------------------------
# Alias lookup
# --------------------------------------------------------------------------

# Match tiers, strongest first. `exact_slug` beats `alias` so that a hint equal
# to a slug already used on disk resolves even when a weaker tier is ambiguous.
_MATCH_TIERS: tuple[str, ...] = ("exact_slug", "alias", "substring")


# The length of the beta-globin minimal promoter that GenScript appends to a
# design element to make the plasmid insert. Measured on the committed GenBank
# files: the "Insert Sequence" feature spans 329 bp, of which the leading 200 bp
# is the design element.
MINP_BETA_GLOBIN_LEN = 129
DESIGN_ELEMENT_LEN = 200


# Keyed on the md5 of the 200 bp DESIGN ELEMENT, uppercased -- not on the 329 bp
# plasmid insert. Verified against the committed GenBank files: for
# 11_6_MHB_rank1_mNeongreen_tol2.gb the leading 200 bp folds to
# 25cb5fbb633c222a5b9b4d2ea7114ae8, which is the key below, while the full 329 bp
# insert folds to 99377df96092c57a656290ff9c1efa3f, which is in no key here.
#
# The consequence is why the name says DESIGN, not INSERT: two plasmids carrying
# the same design element collide on this digest, whatever else differs between
# them -- promoter, backbone, insertion site. A digest from this table identifies
# a design element; it does not identify a plasmid. To tell two plasmids apart,
# hash the insert; the insert digests are tabulated in
# analysis/wetlab-validation-imaging/construct-md5-reference.md.
#
# The live case is one design rebuilt on a second scaffold, which this project has
# already done once in the V1-to-V2 transition. Checked 2026-08-22 against the
# seven committed GenBank files: no two resolvable design elements collide today,
# so this is a hazard to design against rather than an active mismatch.
#
# An earlier version of this comment offered the two V1 arms as the example. That
# was wrong. Those arms differ in enhancer as well as promoter, so a design digest
# separates them. The promoter difference is real and is recorded in the analysis
# README, but it is not an instance of this collision.
MHB_DESIGN_MD5: dict[str, str] = {
    "bf37a3530ffe1b212bd9e93ae3406cea": "ISM-random_seed42",
    "ba892b87ef57ded9e01aedbd740b0350": "ISMps-simple-seed_888",
    "cc996309319459df250a439f47bc1257": "AD-exploit-her5_c1_C",
    "25cb5fbb633c222a5b9b4d2ea7114ae8": "MHB_rank1_joint_48-58",
    "80a8a151c5d457b14dafeef86419fc4b": "MHB_rank10_celltype_48-58",
    "bb1568d3156e90fe09669f45c0646a62": "peak1_MHB_5prime_chr13 (501 bp, inclusive)",
    "b29826bcf3bc6b8d585e2e60c166d064": "peak1_MHB_5prime_chr13 (500 bp, half-open)",
    "61c3721674ea40e17a3c614775401f00": "pax2a_promoter_chr13 (501 bp, inclusive)",
    "f457e705cd7243df7a121df5263a5e0d": "pax2a_promoter_chr13 (500 bp, half-open)",
}


def design_md5(sequence: str) -> str:
    """The identity of a construct is its sequence, not its nickname.

    md5 of the sequence, uppercased, whitespace stripped, no trailing newline.
    Hashes exactly what it is given and folds case, so the same molecule written
    in lower case and in upper case yields one digest.

    Case folding is not cosmetic here. The same 200 bp design element hashes to
    85c88ae60aa1ece866904eb9ba1d1e2a folded and 80ff3255c46e5d0e5142d90e9591f040
    unfolded, and both values have been written down in this project as though
    each were "the" md5 of that sequence. Two digests for one molecule reads as
    two molecules, which is the failure this helper exists to prevent. The folded
    value is the convention; MHB_DESIGN_MD5 is keyed that way.

    To match MHB_DESIGN_MD5, pass the design element. Passing a plasmid insert
    returns a digest that is in no key there -- correctly, because it is a
    different molecule. See the note above that table.

    Element and insert lengths are not fixed across this inventory. Five of the
    seven committed plasmids carry a 200 bp element in a 329 bp insert, but
    U1351696G0-3 carries a 409 bp element in a 538 bp insert. Read the length off
    the GenBank feature rather than assuming 200.
    """
    import hashlib

    folded = "".join(sequence.split()).upper()
    if not folded:
        raise ValueError("design_md5 got an empty sequence")
    return hashlib.md5(folded.encode()).hexdigest()


def lookup_by_md5(parsed: dict[str, Any], digest: str) -> dict[str, Any]:
    """Resolve a construct by its design-element md5, which cannot collide.

    Nine distinct 200 bp molecules answer to "seed42" across the committed MHB
    pools, six to "seed888" and four to "her5_c1_C", and every md5 differs. The
    tracker also holds two names truncated mid-string at an open parenthesis, and
    for `her5_c1_C` the missing tail is what separates four molecules. A spoken
    name is therefore not an identifier here and this function exists so a
    manifest never has to treat one as though it were.

    Returns `digest`, `reference_name` (from the design-side list, or None),
    `resolved` (a tracker construct record, or None), `slug` and `warnings`.
    Reports a reference hit whose tracker row is absent rather than inventing one.
    """
    result: dict[str, Any] = {
        "digest": (digest or "").strip().lower(),
        "reference_name": None,
        "resolved": None,
        "slug": None,
        "warnings": [],
    }
    if len(result["digest"]) != 32:
        result["warnings"].append(
            f"{digest!r} is not a 32-character md5; not attempting a match"
        )
        return result

    name = MHB_DESIGN_MD5.get(result["digest"])
    if name is None:
        result["warnings"].append(
            f"md5 {result['digest']} is in no known design list. It is not any "
            f"construct this repo can name; ask the design side before labelling it."
        )
        result["warnings"].append(
            f"MHB_DESIGN_MD5 is keyed on the {DESIGN_ELEMENT_LEN} bp design "
            f"element, uppercased. If this digest came from a plasmid insert, it "
            f"will always miss: an insert carries a further "
            f"{MINP_BETA_GLOBIN_LEN} bp of beta-globin minimal promoter. Hash the "
            f"leading {DESIGN_ELEMENT_LEN} bp instead. If it came from an "
            f"unfolded sequence, fold the case -- design_md5 does both."
        )
        return result
    result["reference_name"] = name

    needle = normalise_token(name.split(" (")[0])
    for entry in parsed.get("constructs", []):
        if normalise_token(entry["construct_name"]) == needle or entry["construct_slug"] == needle:
            result["resolved"] = entry
            result["slug"] = entry["construct_slug"]
            return result
    result["warnings"].append(
        f"md5 {result['digest']} is {name!r} in the design-side list, and no "
        f"tracker row carries that name. The molecule is identified; its bench "
        f"record is not."
    )
    return result


def lookup_alias(
    parsed: dict[str, Any],
    hint: str,
    *,
    block_id: str | None = None,
    date: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Resolve a Leica series-name hint to a construct.

    Matches in tiers and takes the strongest non-empty tier. When that tier
    holds more than one construct the lookup reports the ambiguity and returns
    no construct, because a silent wrong match here mislabels a figure.

    `block_id` or `date` narrows the search to the constructs recorded in that
    block, which is how a hint ambiguous across the whole workbook resolves: the
    two experiments in this file reuse the token `random`.

    `strict` refuses a hint that resolved on a strong tier while ALSO appearing in
    a weaker one. Without it, `tbxta` resolves to `1_55_attB_1tbxta` on an exact
    slug match and only warns that the string also sits inside
    `3_56_attB_Hs_T3_tbxta`. That is the right default for the notochord round,
    where the operator used `HS_T3` when they meant the other construct, so the
    exact match carries real intent. It is the wrong default for a round where one
    spoken shorthand covers many molecules: nine distinct 200 bp sequences answer
    to "seed42" across the committed MHB pools. Pass `strict=True` there, and key
    the manifest on `lookup_by_md5` instead of on a name.

    Returns `hint`, `resolved` (a construct record or None), `slug`, `tier`,
    `ambiguous`, `matches`, `weaker_matches` and `warnings`.
    """
    result: dict[str, Any] = {
        "hint": hint,
        "normalised_hint": normalise_token(hint),
        "scope": {"block_id": block_id, "date": date},
        "resolved": None,
        "slug": None,
        "tier": None,
        "ambiguous": False,
        "matches": [],
        "weaker_matches": [],
        "warnings": [],
    }

    needle = result["normalised_hint"]
    if not needle:
        result["warnings"].append(f"hint {hint!r} is empty after normalisation")
        return result

    candidates = parsed.get("constructs", [])
    if block_id is not None:
        candidates = [entry for entry in candidates if block_id in entry["blocks"]]
    if date is not None:
        candidates = [entry for entry in candidates if date in entry["dates"]]
    if not candidates:
        result["warnings"].append(
            f"no constructs in scope {result['scope']} to match {hint!r} against"
        )
        return result

    tiers: dict[str, list[dict[str, Any]]] = {tier: [] for tier in _MATCH_TIERS}
    for entry in candidates:
        if needle == entry["construct_slug"]:
            tiers["exact_slug"].append(entry)
        elif needle in entry["aliases"]:
            tiers["alias"].append(entry)
        elif needle in normalise_token(entry["construct_name"]):
            tiers["substring"].append(entry)

    for tier in _MATCH_TIERS:
        hits = tiers[tier]
        if not hits:
            continue
        result["tier"] = tier
        result["matches"] = [
            {"slug": entry["construct_slug"], "construct_key": entry["construct_key"],
             "construct_name": entry["construct_name"], "blocks": entry["blocks"]}
            for entry in hits
        ]
        result["weaker_matches"] = [
            {"slug": entry["construct_slug"], "construct_name": entry["construct_name"],
             "tier": weaker}
            for weaker in _MATCH_TIERS[_MATCH_TIERS.index(tier) + 1 :]
            for entry in tiers[weaker]
        ]
        if len(hits) == 1:
            result["resolved"] = hits[0]
            result["slug"] = hits[0]["construct_slug"]
            if result["weaker_matches"]:
                also = ", ".join(item["construct_name"] for item in result["weaker_matches"])
                if strict:
                    result["resolved"] = None
                    result["slug"] = None
                    result["ambiguous"] = True
                    result["warnings"].append(
                        f"strict: hint {hint!r} resolves to "
                        f"{hits[0]['construct_slug']!r} on an {tier} match, but it "
                        f"also appears in: {also}. Refusing rather than picking. "
                        f"Identify the construct by design-element md5 with lookup_by_md5."
                    )
                else:
                    result["warnings"].append(
                        f"hint {hint!r} resolves to {result['slug']!r} on an "
                        f"{tier} match, but it also appears in: {also}. Confirm "
                        f"before labelling anything with it."
                    )
        else:
            result["ambiguous"] = True
            names = ", ".join(entry["construct_name"] for entry in hits)
            result["warnings"].append(
                f"hint {hint!r} matches {len(hits)} constructs at tier {tier}: "
                f"{names}. Not picking one; narrow by block_id or date, or add "
                f"an alias to the override file."
            )
        return result

    result["warnings"].append(f"hint {hint!r} matches no construct in scope")
    return result
