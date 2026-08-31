#!/usr/bin/env python3
"""Stage 0: turn the wet-lab tracker into a curation manifest.

Reads `Experiments_tracker.xlsx`, writes one CSV row per construct per date, and
marks which rows are `chosen` -- the datasets the imaging pipeline should treat
as successful and carry forward.

Three files come out, next to the tracker's parent directory:

    curation.csv                one row per construct per date
    curation_overrides.yaml     a human edits this; it wins over the tracker
    curation.provenance.json    what was read, what decided what, every warning

The override file is the point of the split. The tracker records counts, and it
records which clutch was wild type, but it never records which construct is the
positive control and which is the design under test. That belongs to a person,
so `role` arrives as `unconfirmed` and stays that way until someone writes it
down in the override file. Every row in the CSV names the source that decided it
in `chosen_source` and `role_source`, so a reader can tell a lab observation
from a human judgement.

On a rerun the override file is never rewritten. If new constructs have appeared
in the tracker since it was created, the script copies it to a timestamped
`.bak-HHMMSS` and appends a commented block naming them, above nothing and
below everything that is already there. It deletes nothing and overwrites
nothing.


What `chosen` means, and what the ranking is not
-----------------------------------------------

`chosen` follows one rule, applied in order, and the override overrides all of
it:

    negative control        chosen, because it measures the GFP floor
    n GFP above zero        chosen
    n GFP is zero           not chosen: no GFP-positive embryos were recorded
    n GFP lossy or absent   not chosen, and `needs_human_decision` is set

The last case is the one that matters. `x`, `?` and `0-1` are not zeroes, and a
block with no `n GFP` column at all says nothing about expression. Those rows
are held back for a person rather than quietly failed.

`n GFP` is a count of glowing embryos made by eye at a dissecting scope, hours
after injection, by someone holding a dish. It is not an imaging measurement, it
has no exposure, no threshold and no segmentation behind it, and two people
would not produce the same number. `rank_within_block` orders the rows by it
because that is the only expression signal the tracker holds -- it is a triage
order for deciding what to image, and it must not appear in a figure as a
result. The `rank_basis` column repeats this on every row.

Usage:
    # Defaults: tracker on scratch, outputs beside its parent
    python scripts/wetlab_validation/00_curate.py

    # Explicit paths
    python scripts/wetlab_validation/00_curate.py \
        --tracker /path/Experiments_tracker.xlsx --out /path/curation.csv

    # Resolve Leica series-name hints against the tracker
    python scripts/wetlab_validation/00_curate.py --resolve tbxta --resolve c02

    # Scope an ambiguous hint to one block
    python scripts/wetlab_validation/00_curate.py --resolve random --scope-block 2026-08-10
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import logging
import shutil
import sys
from pathlib import Path
from typing import Any


def _load_tracker_helpers() -> Any:
    """Import the sibling `_tracker.py` by file path.

    `import _tracker` would work, unlike `import _io`, but every stage in this
    pipeline loads its helpers by path and doing the same here keeps one habit
    rather than two.
    """
    module_path = Path(__file__).resolve().parent / "_tracker.py"
    spec = importlib.util.spec_from_file_location("wetlab_validation_tracker", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the tracker helpers from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_tracker = _load_tracker_helpers()
count_of = _tracker.count_of
lookup_alias = _tracker.lookup_alias
normalise_token = _tracker.normalise_token
parse_tracker = _tracker.parse_tracker

logger = logging.getLogger("wetlab_validation.curate")

DEFAULT_TRACKER = (
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/"
    "tracker/Experiments_tracker.xlsx"
)

RANK_BASIS = "lab_count_by_eye:n_gfp_desc,healthy_desc__not_an_imaging_measurement"

BY_EYE_DISCLAIMER = (
    "n GFP is a count of GFP-positive embryos made by eye at a dissecting "
    "scope. It has no exposure, threshold or segmentation behind it, and it is "
    "not an imaging measurement. rank_within_block is a triage order for "
    "deciding what to image, not a result to report."
)

CURATION_COLUMNS = [
    "block_id",
    "block_kind",
    "date",
    "date_source",
    "seq_id",
    "name_index",
    "construct_name",
    "construct_key",
    "construct_slug",
    "slug_source",
    "role",
    "role_confirmed",
    "role_source",
    "injected_raw",
    "survival_d1_raw",
    "survival_d2_raw",
    "dead_malformed_raw",
    "delayed_raw",
    "healthy_raw",
    "healthy_value",
    "n_gfp_raw",
    "n_gfp_value",
    "n_gfp_lossy",
    "n_gfp_interpretation",
    "total_raw",
    "gfp_evidence",
    "rank_within_block",
    "rank_basis",
    "chosen",
    "chosen_source",
    "chosen_reason",
    "needs_human_decision",
    "concentration_ng_ul",
    "volume_ul",
    "note",
    "warnings",
]


# --------------------------------------------------------------------------
# The chosen rule
# --------------------------------------------------------------------------


def decide_chosen(row: dict[str, Any]) -> dict[str, Any]:
    """Apply the tracker's own rule for whether a row is chosen.

    Returns `chosen` (`true` | `false` | `n/a`), `chosen_source`,
    `chosen_reason`, `needs_human_decision` and `gfp_evidence`.
    """
    n_gfp = count_of(row, "n_gfp")

    if row["block_kind"] == "construct_inventory":
        return {
            "chosen": "n/a",
            "chosen_source": "tracker_rule",
            "chosen_reason": "inventory row: a construct prep, not a dated observation",
            "needs_human_decision": False,
            "gfp_evidence": "not_an_observation",
        }

    if row["role"] == "reagent":
        return {
            "chosen": "n/a",
            "chosen_source": "tracker_rule",
            "chosen_reason": "reagent row, not a construct under test",
            "needs_human_decision": False,
            "gfp_evidence": "not_an_observation",
        }

    if row["role"] == "negative_control":
        return {
            "chosen": "true",
            "chosen_source": "tracker_rule",
            "chosen_reason": (
                "negative control: it carries the GFP floor, so it is needed "
                "whatever its by-eye count says"
            ),
            "needs_human_decision": False,
            "gfp_evidence": "floor_reference",
        }

    if n_gfp["interpretation"] == "column_absent":
        return {
            "chosen": "false",
            "chosen_source": "tracker_rule",
            "chosen_reason": (
                "this block has no 'n GFP' column, so the tracker says nothing "
                "about expression either way"
            ),
            "needs_human_decision": True,
            "gfp_evidence": "not_recorded",
        }

    if n_gfp["interpretation"] == "absent":
        return {
            "chosen": "false",
            "chosen_source": "tracker_rule",
            "chosen_reason": "the 'n GFP' cell is empty for this row",
            "needs_human_decision": True,
            "gfp_evidence": "not_recorded",
        }

    if n_gfp["lossy"]:
        return {
            "chosen": "false",
            "chosen_source": "tracker_rule",
            "chosen_reason": (
                f"'n GFP' reads {n_gfp['raw']!r} ({n_gfp['interpretation']}), "
                f"which is not a count; held back rather than read as zero"
            ),
            "needs_human_decision": True,
            "gfp_evidence": "not_scored" if n_gfp["value"] is None else "ambiguous",
        }

    if (n_gfp["value"] or 0) > 0:
        return {
            "chosen": "true",
            "chosen_source": "tracker_rule",
            "chosen_reason": f"{n_gfp['raw']} GFP-positive embryo(s) counted by eye",
            "needs_human_decision": False,
            "gfp_evidence": "positive",
        }

    return {
        "chosen": "false",
        "chosen_source": "tracker_rule",
        "chosen_reason": "no GFP-positive embryos recorded (n GFP is 0)",
        "needs_human_decision": False,
        "gfp_evidence": "zero",
    }


def rank_rows(rows: list[dict[str, Any]]) -> None:
    """Set `rank_within_block` on each row, in place.

    Ranks only the rows that carry a usable by-eye count, and skips controls and
    reagents, which are not competing for attention. A row with no rank gets an
    empty string rather than a last place it did not earn.
    """
    by_block: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        row["rank_within_block"] = ""
        if row["block_kind"] != "observation":
            continue
        if row["role"] in ("negative_control", "reagent"):
            continue
        n_gfp = count_of(row, "n_gfp")
        if n_gfp["value"] is None:
            continue
        by_block.setdefault(row["block_id"], []).append(row)

    for block_rows in by_block.values():
        ordered = sorted(
            block_rows,
            key=lambda item: (
                -(count_of(item, "n_gfp")["value"] or 0.0),
                -(count_of(item, "healthy")["value"] or 0.0),
                item["construct_slug"],
            ),
        )
        for position, row in enumerate(ordered, start=1):
            row["rank_within_block"] = str(position)


# --------------------------------------------------------------------------
# Overrides
# --------------------------------------------------------------------------

_OVERRIDE_HEADER = """\
# Curation overrides -- edited by a person, and it wins over the tracker.
#
# 00_curate.py reads this file and never rewrites it. When new constructs turn
# up in the tracker the script copies this file to a timestamped .bak-HHMMSS and
# appends a commented block naming them at the end. Nothing above is touched.
#
# Two things the tracker cannot tell us, and this file can.
#
# 1. Which construct is the positive control and which is the design under test.
#    The tracker records neither, so every construct arrives as
#    role: unconfirmed. Write the answer here.
# 2. Whether a dataset is worth carrying forward when the by-eye count is
#    unusable ('x', '?', '0-1') or the block never had an n GFP column.
#
# {disclaimer}
#
# Schema:
#
#   version: 1
#   roles:
#     <slug or alias>:
#       role: positive_control | design | negative_control | reagent
#       confirmed_by: your name
#       note: why
#   datasets:
#     - date: 2026-08-10
#       construct: <slug or alias>
#       chosen: true | false
#       note: why
#   aliases:
#     <extra series-name hint>: <slug>

version: 1
roles: {{}}
datasets: []
aliases: {{}}
"""


def _load_yaml_or_json(path: Path) -> tuple[dict[str, Any], list[str]]:
    """Read the override file. A parse failure is reported, never swallowed."""
    warnings: list[str] = []
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            return json.loads(text) or {}, warnings
        except json.JSONDecodeError as exc:
            warnings.append(f"cannot parse {path} as JSON: {exc}; no overrides applied")
            return {}, warnings
    try:
        import yaml
    except ImportError:
        warnings.append(
            f"pyyaml is not available, so {path} was not read and no overrides "
            f"were applied. Install pyyaml, or use a .json override file."
        )
        return {}, warnings
    try:
        return yaml.safe_load(text) or {}, warnings
    except Exception as exc:  # yaml raises several distinct error types
        warnings.append(f"cannot parse {path} as YAML: {exc}; no overrides applied")
        return {}, warnings


def write_override_template(path: Path, constructs: list[dict[str, Any]]) -> None:
    """Create the override file, with every construct listed as a comment."""
    lines = [_OVERRIDE_HEADER.format(disclaimer=BY_EYE_DISCLAIMER)]
    lines.append(_construct_comment_block(constructs, "constructs found in the tracker"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(lines), encoding="utf-8")
    logger.info("wrote a fresh override template to %s", path)


def _construct_comment_block(constructs: list[dict[str, Any]], title: str) -> str:
    """Render constructs as commented stubs, ready to uncomment and edit."""
    lines = [f"\n# --- {title} ---\n"]
    for entry in constructs:
        confirmed = "confirmed" if entry["role_confirmed"] else "UNCONFIRMED"
        lines.append(
            f"#\n"
            f"# {entry['construct_slug']}  ({entry['role']}, {confirmed})\n"
            f"#   name:    {entry['construct_name']}\n"
            f"#   blocks:  {', '.join(entry['blocks'])}\n"
            f"#   aliases: {', '.join(entry['aliases'][:12])}\n"
        )
        if not entry["role_confirmed"]:
            lines.append(
                f"#   roles:\n"
                f"#     {entry['construct_slug']}:\n"
                f"#       role: design            # or positive_control\n"
                f"#       confirmed_by: \n"
                f"#       note: \n"
            )
    return "".join(lines)


def merge_override_file(
    path: Path, constructs: list[dict[str, Any]]
) -> dict[str, Any]:
    """Load the override file, and append anything it does not yet mention.

    Returns `overrides`, `existed`, `appended` (the slugs named in the appended
    comment), `backup` and `warnings`. Existing content is never modified: the
    only write is an append, and it happens after a copy to `.bak-HHMMSS`.
    """
    report: dict[str, Any] = {
        "path": str(path),
        "existed": path.exists(),
        "overrides": {},
        "appended": [],
        "backup": None,
        "warnings": [],
    }

    if not path.exists():
        write_override_template(path, constructs)
        report["overrides"] = {"version": 1, "roles": {}, "datasets": [], "aliases": {}}
        report["appended"] = [entry["construct_slug"] for entry in constructs]
        return report

    overrides, warnings = _load_yaml_or_json(path)
    report["overrides"] = overrides if isinstance(overrides, dict) else {}
    report["warnings"].extend(warnings)
    if not isinstance(overrides, dict):
        report["warnings"].append(
            f"{path} does not hold a mapping at its top level; no overrides applied"
        )
        report["overrides"] = {}

    existing_text = path.read_text(encoding="utf-8")
    unmentioned = [
        entry
        for entry in constructs
        if entry["construct_slug"] not in existing_text
        and entry["construct_key"] not in existing_text
    ]
    if unmentioned:
        stamp = dt.datetime.now().strftime("%H%M%S")
        backup = path.with_name(f"{path.name}.bak-{stamp}")
        shutil.copy2(path, backup)
        report["backup"] = str(backup)
        block = _construct_comment_block(
            unmentioned, f"added by 00_curate.py on {dt.date.today().isoformat()}"
        )
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(block)
        report["appended"] = [entry["construct_slug"] for entry in unmentioned]
        logger.info(
            "appended %d new construct(s) to %s (backup at %s)",
            len(unmentioned), path, backup,
        )
    return report


def _resolve_override_target(
    parsed: dict[str, Any], target: str
) -> tuple[str | None, list[str]]:
    """Turn an override's construct reference into a construct key."""
    warnings: list[str] = []
    needle = normalise_token(target)
    for entry in parsed["constructs"]:
        if needle in (normalise_token(entry["construct_slug"]), normalise_token(entry["construct_key"])):
            return entry["construct_key"], warnings

    hit = lookup_alias(parsed, target)
    if hit["resolved"] is not None:
        return hit["resolved"]["construct_key"], warnings
    warnings.append(
        f"override names construct {target!r}, which does not resolve to exactly "
        f"one construct in the tracker; that override was not applied"
        + (f" ({hit['warnings'][0]})" if hit["warnings"] else "")
    )
    return None, warnings


def apply_role_overrides(
    rows: list[dict[str, Any]], parsed: dict[str, Any], overrides: dict[str, Any]
) -> list[str]:
    """Apply the `roles` section. Returns warnings.

    This runs before `decide_chosen`, because the chosen rule reads the role: a
    human who corrects a row to `negative_control` has to get the
    negative-control rule applied to it, not the rule for whatever the tracker
    guessed first.
    """
    warnings: list[str] = []

    roles = overrides.get("roles") or {}
    if not isinstance(roles, dict):
        warnings.append("overrides: 'roles' is not a mapping; ignored")
        roles = {}
    for target, spec in roles.items():
        if not isinstance(spec, dict) or "role" not in spec:
            warnings.append(f"overrides: roles[{target!r}] has no 'role'; ignored")
            continue
        key, target_warnings = _resolve_override_target(parsed, str(target))
        warnings.extend(target_warnings)
        if key is None:
            continue
        touched = 0
        for row in rows:
            if row["construct_key"] != key:
                continue
            row["role"] = str(spec["role"])
            row["role_confirmed"] = True
            row["role_source"] = "override"
            note = spec.get("note") or ""
            who = spec.get("confirmed_by") or "unnamed"
            row["role_reason"] = f"confirmed by {who} in the override file" + (
                f": {note}" if note else ""
            )
            touched += 1
        logger.info("override set role=%s on %d row(s) for %s", spec["role"], touched, key)

    return warnings


def apply_dataset_overrides(
    rows: list[dict[str, Any]], parsed: dict[str, Any], overrides: dict[str, Any]
) -> list[str]:
    """Apply the `datasets` section, after the tracker rule has run.

    This is last, so a human promoting or demoting one dataset wins over
    whatever `decide_chosen` concluded. Returns warnings.
    """
    warnings: list[str] = []

    datasets = overrides.get("datasets") or []
    if not isinstance(datasets, list):
        warnings.append("overrides: 'datasets' is not a list; ignored")
        datasets = []
    for spec in datasets:
        if not isinstance(spec, dict) or "construct" not in spec or "chosen" not in spec:
            warnings.append(
                f"overrides: dataset entry {spec!r} needs both 'construct' and "
                f"'chosen'; ignored"
            )
            continue
        key, target_warnings = _resolve_override_target(parsed, str(spec["construct"]))
        warnings.extend(target_warnings)
        if key is None:
            continue
        date = spec.get("date")
        date_text = date.isoformat() if isinstance(date, (dt.date, dt.datetime)) else (
            str(date) if date is not None else None
        )
        if isinstance(date, dt.datetime):
            date_text = date.date().isoformat()

        matched = [
            row
            for row in rows
            if row["construct_key"] == key and (date_text is None or row["date"] == date_text)
        ]
        if not matched:
            warnings.append(
                f"overrides: no row for construct {spec['construct']!r} on date "
                f"{date_text}; that override was not applied"
            )
            continue
        for row in matched:
            row["chosen"] = "true" if bool(spec["chosen"]) else "false"
            row["chosen_source"] = "override"
            note = spec.get("note") or ""
            row["chosen_reason"] = "set in the override file" + (f": {note}" if note else "")
            row["needs_human_decision"] = False
        logger.info(
            "override set chosen=%s on %d row(s) for %s on %s",
            spec["chosen"], len(matched), key, date_text,
        )

    return warnings


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------


def build_csv_row(row: dict[str, Any]) -> dict[str, Any]:
    """Flatten one parsed row into the CSV schema."""
    n_gfp = count_of(row, "n_gfp")
    healthy = count_of(row, "healthy")
    inventory = row.get("inventory", {})

    def raw(field: str) -> str:
        parsed = count_of(row, field)
        return "" if parsed["interpretation"] == "column_absent" else parsed["raw"]

    def value_text(parsed: dict[str, Any]) -> str:
        value = parsed["value"]
        if value is None:
            return ""
        return str(int(value)) if float(value).is_integer() else f"{value:g}"

    return {
        "block_id": row["block_id"],
        "block_kind": row["block_kind"],
        "date": row["date"] or "",
        "date_source": row["date_source"] or "",
        "seq_id": row["seq_id"],
        "name_index": row["name_index"],
        "construct_name": row["construct_name"],
        "construct_key": row["construct_key"],
        "construct_slug": row["construct_slug"],
        "slug_source": row["slug_source"],
        "role": row["role"],
        "role_confirmed": str(row["role_confirmed"]).lower(),
        "role_source": row["role_source"],
        "injected_raw": raw("injected"),
        "survival_d1_raw": raw("survival_d1"),
        "survival_d2_raw": raw("survival_d2"),
        "dead_malformed_raw": raw("dead_malformed"),
        "delayed_raw": raw("delayed"),
        "healthy_raw": raw("healthy"),
        "healthy_value": value_text(healthy),
        "n_gfp_raw": n_gfp["raw"],
        "n_gfp_value": value_text(n_gfp),
        "n_gfp_lossy": str(n_gfp["lossy"]).lower(),
        "n_gfp_interpretation": n_gfp["interpretation"],
        "total_raw": raw("total"),
        "gfp_evidence": row["gfp_evidence"],
        "rank_within_block": row["rank_within_block"],
        "rank_basis": RANK_BASIS if row["rank_within_block"] else "",
        "chosen": row["chosen"],
        "chosen_source": row["chosen_source"],
        "chosen_reason": row["chosen_reason"],
        "needs_human_decision": str(row["needs_human_decision"]).lower(),
        "concentration_ng_ul": (
            inventory.get("concentration", {}).get("raw", "") if inventory else ""
        ),
        "volume_ul": inventory.get("volume_ul", {}).get("raw", "") if inventory else "",
        "note": row["note"],
        "warnings": "; ".join(row["warnings"]),
    }


def write_curation(rows: list[dict[str, Any]], out_path: Path) -> None:
    """Write curation.csv."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CURATION_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(build_csv_row(row))
    logger.info("wrote %d row(s) to %s", len(rows), out_path)


def write_provenance(
    path: Path,
    *,
    tracker: Path,
    parsed: dict[str, Any],
    rows: list[dict[str, Any]],
    override_report: dict[str, Any],
    override_warnings: list[str],
) -> None:
    """Record what was read and what decided each row."""
    digest = hashlib.md5(tracker.read_bytes()).hexdigest() if tracker.exists() else None
    payload = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "generated_by": "scripts/wetlab_validation/00_curate.py",
        "tracker": {
            "path": str(tracker),
            "md5": digest,
            "size_bytes": tracker.stat().st_size if tracker.exists() else None,
        },
        "disclaimer": BY_EYE_DISCLAIMER,
        "counts": {
            "blocks": len(parsed["blocks"]),
            "rows": len(rows),
            "constructs": len(parsed["constructs"]),
            "chosen_true": sum(1 for row in rows if row["chosen"] == "true"),
            "decided_by_override": sum(
                1 for row in rows if row["chosen_source"] == "override"
            ),
            "needs_human_decision": sum(1 for row in rows if row["needs_human_decision"]),
            "role_unconfirmed": sum(1 for row in rows if not row["role_confirmed"]),
        },
        "blocks": [
            {
                "block_id": block["block_id"],
                "kind": block["kind"],
                "date": block["date"],
                "header_row": block["header_row"],
                "columns": {
                    field: {"column": info["column"] + 1, "header": info["header"]}
                    for field, info in block["columns"].items()
                },
                "name_column": block["name_column"],
                "n_rows": len(block["rows"]),
                "notes": block["notes"],
                "warnings": block["warnings"],
            }
            for block in parsed["blocks"]
        ],
        "constructs": [
            {
                "construct_key": entry["construct_key"],
                "construct_slug": entry["construct_slug"],
                "slug_source": entry["slug_source"],
                "construct_name": entry["construct_name"],
                "name_variants": entry["name_variants"],
                "aliases": entry["aliases"],
                "role": entry["role"],
                "role_confirmed": entry["role_confirmed"],
                "blocks": entry["blocks"],
                "dates": entry["dates"],
            }
            for entry in parsed["constructs"]
        ],
        "override_file": {
            "path": override_report["path"],
            "existed_before_this_run": override_report["existed"],
            "backup": override_report["backup"],
            "appended_constructs": override_report["appended"],
        },
        "warnings": {
            "workbook": parsed["warnings"],
            "overrides": override_report["warnings"] + override_warnings,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    logger.info("wrote provenance to %s", path)


def print_summary(
    rows: list[dict[str, Any]],
    parsed: dict[str, Any],
    out_path: Path,
    override_report: dict[str, Any],
    override_warnings: list[str],
) -> None:
    """Print the operator-facing summary."""
    print()
    print("=" * 78)
    print(f"Curation manifest: {out_path}")
    print("=" * 78)
    print(f"  tracker    {parsed['path']}")
    print(f"  blocks     {len(parsed['blocks'])}")
    print(f"  rows       {len(rows)}")
    print(f"  constructs {len(parsed['constructs'])}")
    print()

    for block in parsed["blocks"]:
        columns = ", ".join(
            f"{field}=col{info['column'] + 1}" for field, info in block["columns"].items()
        )
        print(f"  [{block['block_id']}] kind={block['kind']} date={block['date']} "
              f"header_row={block['header_row']} rows={len(block['rows'])}")
        print(f"      columns: {columns or '(none)'}")
        name_column = block["name_column"]
        if name_column:
            collision = name_column["collided_count_field"]
            print(f"      name column: col{name_column['column']} "
                  f"(found by {name_column['source']}"
                  + (f", header says {name_column['header']!r}" if name_column["header"] else "")
                  + ")")
            if collision:
                print(f"      COLLISION: that column is headed {name_column['header']!r}; "
                      f"no {collision!r} recorded for this block")
        for warning in block["warnings"]:
            print(f"      WARNING {warning}")
        for note in block["notes"]:
            print(f"      note (row {note['excel_row']}): {note['text']}")
    print()

    print("  chosen datasets")
    chosen = [row for row in rows if row["chosen"] == "true"]
    if not chosen:
        print("      (none)")
    for row in sorted(chosen, key=lambda item: (item["date"] or "", item["construct_slug"])):
        print(f"      {row['date']}  {row['construct_slug']:<16} "
              f"role={row['role']:<17} by={row['chosen_source']:<13} {row['chosen_reason']}")
    print()

    held = [row for row in rows if row["needs_human_decision"]]
    if held:
        print(f"  held for a human: {len(held)} row(s)")
        for row in sorted(held, key=lambda item: (item["date"] or "", item["construct_slug"])):
            print(f"      {row['date'] or '(no date)'}  {row['construct_slug']:<16} "
                  f"{row['chosen_reason']}")
        print()

    unconfirmed = sorted({row["construct_slug"] for row in rows if not row["role_confirmed"]})
    if unconfirmed:
        print(f"  role unconfirmed: {len(unconfirmed)} construct(s). The tracker never "
              f"says which is the")
        print("  positive control and which is the design under test. Confirm in "
              f"{Path(override_report['path']).name}:")
        print(f"      {', '.join(unconfirmed)}")
        print()

    print("  ranking")
    print(f"      {BY_EYE_DISCLAIMER}")
    print()

    print(f"  override file: {override_report['path']}")
    if not override_report["existed"]:
        print("      created fresh; no override is active yet")
    else:
        print("      read; existing content left byte-for-byte intact")
    if override_report["backup"]:
        print(f"      backed up to {override_report['backup']} before appending")
    if override_report["appended"]:
        print(f"      appended {len(override_report['appended'])} construct(s) as "
              f"comments: {', '.join(override_report['appended'])}")
    applied = [row for row in rows if row["chosen_source"] == "override"]
    role_applied = [row for row in rows if row["role_source"] == "override"]
    print(f"      overrides applied: {len(applied)} chosen, {len(role_applied)} role")
    for warning in override_report["warnings"] + override_warnings:
        print(f"      WARNING {warning}")
    print()

    if parsed["warnings"]:
        print("  workbook warnings")
        for warning in parsed["warnings"]:
            print(f"      {warning}")
        print()


def print_resolutions(
    parsed: dict[str, Any], hints: list[str], block_id: str | None, date: str | None
) -> None:
    """Resolve series-name hints and print what each one did."""
    print("=" * 78)
    print("Series-name hint resolution")
    if block_id or date:
        print(f"  scope: block_id={block_id} date={date}")
    print("=" * 78)
    for hint in hints:
        result = lookup_alias(parsed, hint, block_id=block_id, date=date)
        verdict = (
            f"-> {result['slug']}"
            if result["resolved"] is not None
            else ("-> AMBIGUOUS, not picking" if result["ambiguous"] else "-> no match")
        )
        print(f"  {hint!r:<12} tier={str(result['tier']):<12} {verdict}")
        for match in result["matches"]:
            print(f"      match  {match['slug']:<16} {match['construct_name']}")
        for match in result["weaker_matches"]:
            print(f"      weaker {match['slug']:<16} {match['construct_name']} "
                  f"(tier {match['tier']})")
        for warning in result["warnings"]:
            print(f"      WARNING {warning}")
    print()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tracker",
        default=DEFAULT_TRACKER,
        help=f"tracker workbook (default: {DEFAULT_TRACKER})",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="curation CSV path (default: <tracker>/../../curation.csv)",
    )
    parser.add_argument(
        "--overrides",
        default=None,
        help="override file, .yaml or .json (default: <out-dir>/curation_overrides.yaml)",
    )
    parser.add_argument(
        "--resolve",
        action="append",
        default=[],
        metavar="HINT",
        help="resolve a Leica series-name hint to a construct; repeatable",
    )
    parser.add_argument(
        "--scope-block",
        default=None,
        help="restrict --resolve to one block, e.g. 2026-08-10",
    )
    parser.add_argument(
        "--scope-date",
        default=None,
        help="restrict --resolve to one ISO date",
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

    tracker = Path(args.tracker)
    if not tracker.exists():
        logger.error("tracker not found at %s", tracker)
        return 1

    out_path = Path(args.out) if args.out else tracker.parent.parent / "curation.csv"
    override_path = (
        Path(args.overrides) if args.overrides else out_path.parent / "curation_overrides.yaml"
    )

    parsed = parse_tracker(tracker)
    if not parsed["rows"]:
        logger.error("no rows parsed from %s", tracker)
        for warning in parsed["warnings"]:
            logger.error("  %s", warning)
        return 1

    rows = parsed["rows"]
    override_report = merge_override_file(override_path, parsed["constructs"])
    overrides = override_report["overrides"]

    # Order matters: a role override has to land before the chosen rule reads
    # the role, and a dataset override has to land after it, to win.
    override_warnings = apply_role_overrides(rows, parsed, overrides)
    for row in rows:
        row.update(decide_chosen(row))
    rank_rows(rows)
    override_warnings += apply_dataset_overrides(rows, parsed, overrides)

    write_curation(rows, out_path)
    write_provenance(
        out_path.with_suffix(".provenance.json"),
        tracker=tracker,
        parsed=parsed,
        rows=rows,
        override_report=override_report,
        override_warnings=override_warnings,
    )
    print_summary(rows, parsed, out_path, override_report, override_warnings)

    if args.resolve:
        print_resolutions(parsed, args.resolve, args.scope_block, args.scope_date)

    return 0


if __name__ == "__main__":
    sys.exit(main())
