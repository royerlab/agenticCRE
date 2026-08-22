#!/usr/bin/env python
"""One entry point: a raw root in, an organised `post-processed/` tree out.

The stages already exist as modules and this drives them rather than repeating
them. It loads `00_curate.py`'s manifest through `_tracker.py`, walks the raw
tree with `_ingest.discover_datasets`, hands the Leica series to
`07_render_lif.py`, and writes the one artifact no stage owns: a cumulative
`INDEX.md` at the tree root.

    curate (verify)  ->  discover  ->  plan  ->  render  ->  index

What this module adds, and it is only these four things:

1. A resume rule. Every dataset gets a state -- MISSING, INCOMPLETE, SUPERSEDED or
   COMPLETE -- computed by a pure function from the dataset's own
   `panel_metadata.json`, the files actually on disk, and the class digests this
   run derives fresh from the `.lif`. Only COMPLETE is skipped, and the skip is
   printed with its reason. SUPERSEDED is the state that makes the resume rule worth
   having: a panel whose filename carries a class digest the current code no
   longer derives is not finished work, it is output from a superseded run, and
   it is re-rendered and named. The word is SUPERSEDED and not STALE because
   `07_render_lif.py` already prints STALE for a panel with no row in its own
   invocation, which is a different thing, and one word may not carry two meanings
   inside one tree.

2. A dry run that cannot write. Every write in this module goes through
   `_write_text`, which raises when the run is a dry run. The plan is therefore
   printed by a code path that has no way to leave a file behind, and a self-test
   drives that raise.

3. A provenance tag on every value it emits. Five tags, inherited from the
   renderer: [M] measured from pixels, [F] read from the file and verified
   against nothing, [T] resolved through the tracker, [I] inferred by a stated
   rule, [U] unconfirmed. The lateral calibration is why the split matters and
   this module prints that example: the Micro-Manager metadata says 0.14 um/px
   [F] and that value is a stale preset, superseded by 0.73 +/- 0.01 um/px [I]
   inferred from tile geometry. [F] is not [M], and a value that is present and
   wrong outranks a value that is absent as a hazard.

4. A loud, itemised refusal of the Micro-Manager data. See below.

The Micro-Manager path is OUT OF SCOPE for this driver, deliberately
--------------------------------------------------------------------
It is not half-supported and it is not silently dropped. The driver discovers
those datasets, names every one of them on stdout, gives them a section in
`INDEX.md`, and a self-test asserts that such a record raises if it ever reaches
the render selection. Four reasons, each measured from the files rather than
assumed:

* No acquisition-class key exists for it. The renderer's key is derived by
  diffing every attribute of the Leica `Image` XML subtree across the series in
  one `.lif`. Micro-Manager metadata has no such subtree, so no digest can be
  computed, so no verdict can be assigned -- and a panel in this tree carries its
  verdict and its digest in its own filename. A Micro-Manager panel here would
  wear a comparability token it did not earn.

* The data is a z-stack, not a plane. Measured through `_io.probe_ome_tiff`:
  `ZCYX`, 16 planes for one dataset and 11 for the other, 2 channels,
  2448 x 2048. Every panel in this tree is a single optical plane and the tree's
  rules forbid projection, extended depth of field and focus-window selection.
  A Micro-Manager panel needs exactly one of those choices, and the two datasets
  do not even offer the same depth to choose from. `05_qc_render.py` is that
  data's renderer, it already makes those choices explicitly, and its panels sit
  under `qc/panels/`.

* The dataset id is not a unique key there. Measured from discovery:
  `20260810_tbxta_embryo3_002_1` names both `Pos0` and `Pos1`, two fields of
  view. This tree's directory name IS the dataset id and the filename template
  has no group for a stage position, so the two would collide in one directory.

* Its lateral calibration is inferred, not read. The panel filename prints
  um/px, and in this tree that group is [F]. For the Micro-Manager data the
  file's own value is a stale preset and the usable value is [I] with a stated
  uncertainty. One filename group cannot mean two things.

Supporting it properly needs a class key for Micro-Manager acquisitions, a
projection decision recorded in the filename, a position group in the template,
and a provenance marker on um/px. That is a change to the tree's contract, so it
is a human decision and not a flag.

The exported RGB TIFFs beside the `.lif` are excluded for the reason the
renderer already gives: 8-bit photometric RGB, three samples per pixel, the
lookup table baked in and the 16-bit range gone. They are provenance and nothing
is rendered from them.

Two limits worth knowing before you read the output
---------------------------------------------------
* `COMPARABILITY.csv` and `COMPARABILITY.md` are written by the renderer and are
  scoped to the selection of the invocation that wrote them. An unfiltered run
  therefore invokes the renderer once for the whole file rather than once per
  construct, so those two stay cumulative; a run narrowed by `--construct` or
  `--only-chosen` leaves them holding that narrower scope and says so on stdout.
  `INDEX.md` is cumulative either way: it is rebuilt from every series in the
  `.lif` on every run, whatever was rendered.

* Each per-dataset `README.md` reproduces itself with the renderer's command,
  because the renderer writes its own name into that section. The driver command
  for the same output is recorded in `INDEX.md`.

Nothing is ever deleted. Overwriting this driver's own output is the only
mutation it performs, a stale file is named and left, and a self-test asserts no
deletion call exists in this source. This filesystem has no snapshots and no
trash.

Run `--selftest` first. Most of the tests drive a mutated input through a check
and require it to go red, because a check that cannot fail is worse than no
check.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent


def _load_module(path: Path, name: str) -> Any:
    """Load a sibling by file location.

    `import _io` returns the CPython builtin behind the stdlib `io`, which
    outranks every `sys.path` entry, so every sibling in this directory loads by
    path. The renderer's own header says the same thing for the same reason.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_ingest = _load_module(_HERE / "_ingest.py", "wetlab_validation_ingest_driver")
_tracker = _load_module(_HERE / "_tracker.py", "wetlab_validation_tracker_driver")
_render = _load_module(_HERE / "07_render_lif.py", "wetlab_validation_render_lif")

# Reused, never reimplemented. Every one of these has tests in the module that
# owns it; a second copy here would drift from those tests.
discover_datasets = _ingest.discover_datasets
assert_under_output_root = _render.assert_under_output_root
refuse_raw_tree_output = _render.refuse_raw_tree_output
check_vocabulary = _render.check_vocabulary
check_figure_set = _render.check_figure_set
parse_panel_filename = _render.parse_panel_filename
scan_source_for_deletion = _render.scan_source_for_deletion
read_lif_series = _render.read_lif_series
build_series_records = _render.build_series_records
partition_classes = _render.partition_classes
diff_attributes = _render.diff_attributes
check_attribute_coverage = _render.check_attribute_coverage
render_batch = _render.render_batch
load_construct_table = _render.load_construct_table
read_curation = _render.read_curation
tracker_date = _render.tracker_date
curated_gfp_count = _render.curated_gfp_count

ROLES = _render.ROLES
ROLE_BF = _render.ROLE_BF
ROLE_FP = _render.ROLE_FP
VERDICT_PAIR = _render.VERDICT_PAIR
VERDICT_SOLO = _render.VERDICT_SOLO
VERDICT_REFUSED = _render.VERDICT_REFUSED
TAG_LEGEND = _render.TAG_LEGEND
ALLOWLIST_SIGNED_BY = _render.ALLOWLIST_SIGNED_BY

DEFAULT_RAW_ROOT = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation")
DEFAULT_OUT_ROOT = DEFAULT_RAW_ROOT / "post-processed"
DEFAULT_CURATION = DEFAULT_RAW_ROOT / "curation.csv"

# The conventional raw subtrees. Walking the whole base instead picks up derived
# TIFFs from `figures/` and `quant/` -- measured: 19 exported TIFFs from a
# base-level walk against 7 that actually sit beside the `.lif` -- and a pipeline
# output is not a pipeline input.
#
# Read from the renderer rather than restated. The two copies of this list drifted
# into two different guards: this file checked `out_root.name in RAW_SUBTREE_NAMES`
# and the renderer checked the same thing twice in one condition, and neither
# looked past the last path component. One list and one guard now.
RAW_SUBTREE_NAMES = _render.RAW_SUBTREE_NAMES

IN_SCOPE_SOURCE_KIND = "lif_series"
MANIFEST_NAME = "panel_metadata.json"
README_NAME = "README.md"
INDEX_NAME = "INDEX.md"
EXPECTED_MANIFEST_SCHEMA = "lif_panel_metadata_v1"

STATE_MISSING = "MISSING"
STATE_INCOMPLETE = "INCOMPLETE"
STATE_SUPERSEDED = "SUPERSEDED"
STATE_COMPLETE = "COMPLETE"
STATES_NEEDING_WORK = (STATE_MISSING, STATE_INCOMPLETE, STATE_SUPERSEDED)

# --------------------------------------------------------------------------
# Why the Micro-Manager data does not enter this tree
# --------------------------------------------------------------------------
#
# Every entry carries the measurement behind it. The list is printed on stdout
# and written into `INDEX.md`, so the refusal survives someone reading only one
# of the two.

MM_OUT_OF_SCOPE = (
    ("no acquisition class key",
     "The renderer derives the class key by diffing every attribute of the Leica Image XML "
     "subtree across the series of one .lif. Micro-Manager metadata carries no such subtree, "
     "so no digest exists, so no verdict exists -- and every panel in this tree prints its "
     "verdict and its digest in its own filename.",
     "[I] derived from how the key is built"),
    ("a z-stack, not a plane",
     "Measured through _io.probe_ome_tiff: axes ZCYX, 16 planes for "
     "20260810_randomseed_embryo1_002_1 and 11 for 20260810_tbxta_embryo3_002_1, 2 channels, "
     "2448 x 2048. This tree renders single planes and forbids projection, extended depth of "
     "field and focus-window selection. A panel from that data needs one of those choices, and "
     "the two datasets do not offer the same depth to choose from.",
     "[M] measured from the files"),
    ("the dataset id is not a unique key there",
     "Measured from discovery: 20260810_tbxta_embryo3_002_1 names both Pos0 and Pos1, two "
     "fields of view. The directory name in this tree IS the dataset id and the filename "
     "template has no group for a stage position, so the two would collide in one directory.",
     "[M] measured from discovery"),
    ("um/px means something else there",
     "The filename prints um/px and in this tree that group is read from the file. For the "
     "Micro-Manager data the file's own 0.14 um/px is a stale preset and the usable value is "
     "0.73 +/- 0.01 um/px inferred from tile geometry. One filename group cannot carry two "
     "provenances.",
     "[F] 0.14 against [I] 0.73"),
)

MM_RENDERER = ("05_qc_render.py renders that data, makes its projection choice explicitly, and "
               "writes its panels under qc/panels/.")

MM_WHAT_SUPPORT_WOULD_TAKE = (
    "a class key for Micro-Manager acquisitions, derived from its own metadata the same way",
    "the projection choice recorded in the filename, since it changes every pixel",
    "a stage-position group in the filename template, so two fields of view cannot collide",
    "a provenance marker on um/px, so an inferred scale cannot be read as a value from a file",
)

EDITED_OUT_OF_SCOPE = (
    "8-bit photometric RGB, three samples per pixel, the lookup table baked in and the 16-bit "
    "range gone, so measurement_safe is false. Provenance only; nothing is rendered from them."
)

# --------------------------------------------------------------------------
# The lateral calibration, as the worked example of why the tags exist
# --------------------------------------------------------------------------
#
# Read from `02_to_zarr.py` and `06_quantify.py`, which own the derivation. The
# two of them quote it to different precision -- 0.73 with a stated spread and
# 0.7310 -- and that disagreement is reported rather than averaged away.

LATERAL_CALIBRATION_EXAMPLE = (
    ("Micro-Manager metadata, as recorded", "0.14 um/px", "[F]",
     "A stale preset, wrong by about 5x. It contradicts its own data: at 0.14 um/px the "
     "561.401 um stage offset between the two tbxta positions would be 4010 px, more than the "
     "2048 px image height, so the two tiles could not overlap -- and they do."),
    ("Micro-Manager, usable value", "0.73 +/- 0.01 um/px", "[I]",
     "Inferred from tile geometry: 561.401 um of stage Y travel divided by the image shift that "
     "travel produces, from normalised cross-correlation. Four shift estimates, 768 to 775 px, "
     "imply 0.7244 to 0.7310 um/px, and that spread is the uncertainty. 02_to_zarr.py stores "
     "0.73 to two significant figures; 06_quantify.py uses 0.7310. The disagreement is real and "
     "is not averaged here."),
    ("Leica .lif, per series", "0.6239 to 3.4092 um/px", "[F]",
     "Every series carries its own lateral calibration and its own magnification, read from the "
     "Leica XML. The series NAME is nominal and disagrees with the file -- tbxta-mounted-4x "
     "reports 3.296x -- so the metadata decides and the name is a cross-check."),
)

# --------------------------------------------------------------------------
# Curation vocabulary translation
# --------------------------------------------------------------------------
#
# The manifest's own column values collide with the renderer's vocabulary rule:
# `gfp_evidence` takes a value that is an absolute expression call, `role` takes
# one that is a role claim, and `chosen_reason` contains both. So the manifest is
# read for its decision and its count, and its wording is translated before
# anything is emitted. `check_vocabulary` runs over the finished index and turns
# a slip into a hard failure rather than a warning.
#
# An unrecognised code raises. A new code could carry a claim nobody has vetted,
# and failing closed with the code named is cheaper than emitting it.

EVIDENCE_TRANSLATION = {
    "positive": "count_above_zero",
    "zero": "count_is_zero",
    "ambiguous": "count_not_a_whole_number",
    "not_recorded": "count_not_recorded",
    "not_scored": "count_not_scored",
    "column_absent": "count_column_absent",
    "floor_reference": "floor_reference",
    "not_an_observation": "not_an_observation",
    "": "no_evidence_code_in_the_manifest",
}

# Never emitted, whatever the manifest says. The tracker does not confirm which
# arm a construct is and this project had them backwards once.
NEVER_EMITTED_CURATION_COLUMNS = ("role", "role_source", "role_confirmed", "chosen_reason")


# --------------------------------------------------------------------------
# Stage 1  the curated manifest
# --------------------------------------------------------------------------


def require_curation(path: Path) -> dict[str, Any]:
    """Verify the curated manifest and describe it. Never regenerate it.

    `00_curate.py` writes `curation.csv` beside the raw tree, which is outside
    this driver's output root. Running it from here would break the one property
    that makes the driver safe to point at a shared filesystem: every write it
    performs resolves under the output root. So the manifest is an input. When it
    is absent the driver prints the command that makes it and stops, which is
    also what stops a run from quietly resolving every construct slug off a
    series-name token instead of the tracker.
    """
    if not path.exists():
        return {
            "present": False, "path": str(path), "rows": [],
            "command": ("module load anaconda\n"
                        "export PYTHONPATH=/hpc/scratch/group.data.science/yang-joon.kim/"
                        "agenticCRE-validation-pylibs:$PYTHONPATH\n"
                        f"conda run -n viscy python {(_HERE / '00_curate.py')} \\\n"
                        f"    --out {path}"),
        }
    rows = read_curation(path)
    stat = path.stat()
    return {
        "present": True,
        "path": str(path),
        "rows": rows,
        "n_rows": len(rows),
        "bytes": stat.st_size,
        "modified_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(stat.st_mtime)),
        "columns": sorted(rows[0].keys()) if rows else [],
    }


def translate_evidence(code: str | None, where: str) -> str:
    """Map a manifest evidence code onto a word this tree is allowed to emit."""
    key = (code or "").strip()
    if key not in EVIDENCE_TRANSLATION:
        raise AssertionError(
            f"{where}: the curated manifest carries the evidence code {key!r}, which has no "
            "translation in EVIDENCE_TRANSLATION. An untranslated code could carry a claim "
            "nobody has vetted into the emitted index, so the run stops instead. Add the code "
            "with a reviewed replacement."
        )
    return EVIDENCE_TRANSLATION[key]


def curation_summary(rows: list[dict[str, str]], date: str | None) -> dict[str, Any]:
    """One entry per construct the manifest records for this date, already translated.

    `date` arrives compact, as the path carries it, and is converted to the
    tracker's own format before matching. The two formats have to stay separate:
    a compact date matches none of the tracker's strings.
    """
    wanted = tracker_date(date)
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("block_kind") == "construct_inventory":
            continue
        if wanted and row.get("date") != wanted:
            continue
        slug = row.get("construct_slug") or ""
        if not slug:
            continue
        where = f"curation.csv row for {slug!r} on {wanted}"
        out[slug] = {
            "construct_slug": slug,
            "construct_name": row.get("construct_name") or "",
            "chosen": (row.get("chosen") or "").strip(),
            "evidence": translate_evidence(row.get("gfp_evidence"), where),
            "scored_count": (row.get("n_gfp_value") or "").strip(),
            "scored_count_raw": (row.get("n_gfp_raw") or "").strip(),
            "needs_human_decision": (row.get("needs_human_decision") or "").strip(),
            "date": row.get("date") or "",
        }
    return out


def chosen_slugs(summary: dict[str, Any]) -> set[str]:
    """The constructs the manifest marks chosen. `--only-chosen` uses exactly this."""
    return {slug for slug, info in summary.items() if info["chosen"] == "true"}


# --------------------------------------------------------------------------
# Stage 2  discovery
# --------------------------------------------------------------------------


def raw_subtrees(root: Path) -> dict[str, Any]:
    """Decide which subtrees of the raw root to walk, and say why.

    The conventional subtrees are walked when they exist. Walking the base
    instead reaches `figures/` and `quant/`, whose exported TIFFs are outputs of
    this pipeline, and an output read back as an input is how a derived mask
    becomes a dataset.
    """
    named = [root / name for name in RAW_SUBTREE_NAMES if (root / name).is_dir()]
    if named:
        return {"roots": named, "rule": (
            f"walked the conventional raw subtree(s) {[p.name for p in named]} under {root}. "
            "The base itself is not walked: it holds figures/ and quant/, whose exported TIFFs "
            "are outputs of this pipeline.")}
    return {"roots": [root], "rule": (
        f"neither {RAW_SUBTREE_NAMES} exists under {root}, so the root itself was walked. "
        "Anything derived that sits under it will appear in the excluded list.")}


def discover(root: Path) -> dict[str, Any]:
    """Walk the raw root and split every record by whether this driver renders it."""
    choice = raw_subtrees(root)
    records: list[dict[str, Any]] = []
    for subtree in choice["roots"]:
        records.extend(discover_datasets(subtree))

    in_scope = [r for r in records if r["source_kind"] == IN_SCOPE_SOURCE_KIND]
    micromanager = [r for r in records if r["source_kind"] == "mm_ometiff"]
    exported = [r for r in records if r["source_kind"] == "edited_tiff"]
    other = [r for r in records
             if r["source_kind"] not in (IN_SCOPE_SOURCE_KIND, "mm_ometiff", "edited_tiff")]
    lif_files = sorted({Path(r["path"]) for r in in_scope})
    return {
        "rule": choice["rule"],
        "roots": choice["roots"],
        "records": records,
        "counts": Counter(r["source_kind"] for r in records),
        "in_scope": in_scope,
        "micromanager": micromanager,
        "exported": exported,
        "other": other,
        "lif_files": lif_files,
    }


def assert_render_selection(records: list[dict[str, Any]]) -> None:
    """Nothing but a Leica series may reach the renderer.

    Structural rather than documented: the render stage calls this on its own
    selection, so there is no path from a Micro-Manager record or an exported RGB
    TIFF to a panel in this tree. The mutation test injects one of each and
    requires the raise.
    """
    offenders = [r for r in records if r.get("source_kind") != IN_SCOPE_SOURCE_KIND]
    if offenders:
        listing = "\n".join(
            f"    {r.get('source_kind')}  {Path(str(r.get('path'))).name}" for r in offenders)
        raise AssertionError(
            f"{len(offenders)} record(s) that this driver does not render reached the render "
            f"selection:\n{listing}\n"
            "  The Micro-Manager data has no acquisition class key, no single plane and no "
            "unique dataset id in this tree; the exported RGB TIFFs have no 16-bit range. "
            "Both are reported and neither is rendered."
        )


# --------------------------------------------------------------------------
# Stage 3  the plan
# --------------------------------------------------------------------------


def build_plan(lif_path: Path, curation_path: Path, tracker_path: Path) -> dict[str, Any]:
    """The metadata-only plan for one `.lif`: every dataset, before any pixel is read.

    The class partition runs over every series in the file, whatever a filter
    selects, because a class range depends on every member of its class. A filter
    decides what gets written and never what a range is built from.

    Two things a plan cannot know. The gates need pixels, so a fluorescence class
    with two or more members is `PAIR or REFUSED` here and resolves only when the
    renderer runs. And vmin/vmax are measured, so the display group of a filename
    is not predictable -- which is why a dry run prints the directory and the
    channel rather than a filename it would have to invent.
    """
    read = read_lif_series(lif_path)
    parsed_tracker = load_construct_table(tracker_path, curation_path)
    date = _ingest._date_from_parts(lif_path.parts)
    records = build_series_records(read, parsed_tracker, lif_path, date)
    diff = diff_attributes([r["flat_attributes"] for r in records])
    coverage = check_attribute_coverage(diff)
    classes = partition_classes(records)

    entries = []
    for record in records:
        channels = {}
        for role in ROLES:
            digest = record["class_hash"][role]
            info = classes[digest]
            if role == ROLE_BF:
                verdict = VERDICT_SOLO
                basis = "brightfield is a locator and never pools"
            elif info["n_members"] == 1:
                verdict = VERDICT_SOLO
                basis = "the class has one member, so there is no pooled range to build"
            else:
                verdict = f"{VERDICT_PAIR} or {VERDICT_REFUSED}"
                basis = f"{info['n_members']} members; the gates need pixels to decide"
            channels[role] = {
                "class_hash": digest,
                "class_n_members": info["n_members"],
                "class_members": list(info["members"]),
                "verdict_planned": verdict,
                "verdict_basis": basis,
                "exposure_ms": record["exposure_ms"][role],
                "emission_nm": record["emission_nm"][role],
                "fluo_cube": record["fluo_cube"][role],
            }
        entries.append({
            "dataset_id": record["dataset_id"],
            "series_index": record["series_index"],
            "series_name": record["series_name"],
            "construct_slug": record["construct_slug"],
            "construct_name": record["construct"].get("construct_name"),
            "construct_tier": record["construct"].get("tier"),
            "construct_hint": record["construct"].get("hint"),
            "magnification": record["magnification"],
            "magnification_from_name": record["magnification_from_name"],
            "pixel_size_um": record["pixel_size_um"],
            "numerical_aperture": record["numerical_aperture"],
            "objective_name": record["objective_name"],
            "shape": record["shape"],
            "n_z": record["n_z"],
            "class_hash": {role: record["class_hash"][role] for role in ROLES},
            "channels": channels,
            "source_lif": record["source_lif"],
            "identity_warnings": list(record["identity_warnings"]),
        })
    entries.sort(key=lambda e: (e["construct_slug"] or "", e["series_index"]))
    return {
        "lif_path": lif_path, "date": date, "read": read, "records": records,
        "classes": classes, "entries": entries, "coverage": coverage,
        "resolution_route": parsed_tracker.get("resolution_route", "unknown"),
        "tracker_path": str(tracker_path),
    }


# --------------------------------------------------------------------------
# Stage 4  the resume rule
# --------------------------------------------------------------------------


def read_manifest(directory: Path) -> dict[str, Any] | None:
    """Read one dataset's `panel_metadata.json`, or None. Malformed reads as absent."""
    path = directory / MANIFEST_NAME
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def dataset_state(entry: dict[str, Any], manifest: dict[str, Any] | None,
                  present: set[str]) -> dict[str, Any]:
    """Decide whether one dataset's outputs are finished work. Pure, on purpose.

    Takes the plan entry, the manifest as parsed, and the set of filenames in the
    directory -- no filesystem access -- so the mutation tests can drive every
    branch without writing or removing a file. This filesystem has no snapshots
    and no trash, and a test that has to delete something to prove a point is a
    test that can delete the wrong thing.

    SUPERSEDED is the state that earns the rule. A panel whose filename carries a class
    digest this run no longer derives was produced by superseded code or from a
    superseded file. It is not finished work. It is re-rendered and named, never
    skipped and never removed.
    """
    dataset = entry["dataset_id"]
    if manifest is None:
        return {"dataset_id": dataset, "state": STATE_MISSING,
                "reason": f"no {MANIFEST_NAME} in the directory"}
    if manifest.get("schema") != EXPECTED_MANIFEST_SCHEMA:
        return {"dataset_id": dataset, "state": STATE_SUPERSEDED,
                "reason": (f"{MANIFEST_NAME} carries schema {manifest.get('schema')!r}, and this "
                           f"driver reads {EXPECTED_MANIFEST_SCHEMA!r}")}
    if README_NAME not in present:
        return {"dataset_id": dataset, "state": STATE_INCOMPLETE,
                "reason": f"{MANIFEST_NAME} is there but {README_NAME} is not"}

    panels = manifest.get("panels") or []
    if not panels:
        return {"dataset_id": dataset, "state": STATE_INCOMPLETE,
                "reason": f"{MANIFEST_NAME} lists no panel"}

    absent = [p["filename"] for p in panels if p["filename"] not in present]
    if absent:
        return {"dataset_id": dataset, "state": STATE_INCOMPLETE,
                "reason": f"{len(absent)} listed panel(s) not on disk: {absent}"}

    roles_present = {p["channel_role"] for p in panels}
    missing_roles = [role for role in ROLES if role not in roles_present]
    if missing_roles:
        return {"dataset_id": dataset, "state": STATE_INCOMPLETE,
                "reason": (f"no panel for channel(s) {missing_roles}. A channel the renderer "
                           "withheld by a gate reads the same way here, so it is re-rendered "
                           "and the withholding is reported again")}

    drifted = []
    for panel in panels:
        parsed = parse_panel_filename(panel["filename"])
        expected = entry["class_hash"].get(parsed["channel_role"])
        if expected != parsed["class8"]:
            drifted.append(f"{parsed['channel_role']} panel carries class {parsed['class8']} "
                           f"but this run derives {expected}")
    if drifted:
        return {"dataset_id": dataset, "state": STATE_SUPERSEDED,
                "reason": "; ".join(drifted)}

    return {"dataset_id": dataset, "state": STATE_COMPLETE,
            "reason": (f"{len(panels)} panel(s), {README_NAME} and {MANIFEST_NAME} on disk, and "
                       "every panel's class digest matches the one derived this run"),
            "generated_utc": manifest.get("generated_utc"),
            "panels": [p["filename"] for p in panels]}


def plan_states(entries: list[dict[str, Any]], out_root: Path) -> dict[str, dict[str, Any]]:
    """Run `dataset_state` over the plan against what is on disk now."""
    states = {}
    for entry in entries:
        directory = out_root / entry["dataset_id"]
        present = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
        state = dataset_state(entry, read_manifest(directory), present)
        state["directory"] = str(directory)
        state["construct_slug"] = entry["construct_slug"]
        states[entry["dataset_id"]] = state
    return states


def constructs_needing_work(entries: list[dict[str, Any]],
                            states: dict[str, dict[str, Any]],
                            force: bool) -> dict[str, list[str]]:
    """Group the datasets that need rendering by construct.

    The renderer takes a construct filter and no finer one, so the construct is
    the granularity at which work can be skipped. A construct with one dataset
    needing work is re-rendered whole and its already-finished datasets are
    overwritten with their own content. That is stated rather than hidden: the
    alternative is a per-dataset filter inside the renderer, which is a change to
    a module this driver does not modify.
    """
    needing: dict[str, list[str]] = {}
    for entry in entries:
        state = states[entry["dataset_id"]]["state"]
        if force or state in STATES_NEEDING_WORK:
            needing.setdefault(entry["construct_slug"] or "unresolved", []).append(
                entry["dataset_id"])
    return needing


def render_invocations(needing: dict[str, list[str]], selected: list[dict[str, Any]],
                      entries: list[dict[str, Any]]) -> list[str | None]:
    """The construct filter for each renderer invocation this run needs.

    One invocation with no filter when the work is the whole file, and one per
    construct otherwise. The reason is not speed, though a whole-file invocation
    measures each channel once instead of once per construct: the renderer scopes
    `COMPARABILITY.csv` and `COMPARABILITY.md` to its own invocation, so looping
    per construct over an unfiltered run leaves those two holding whichever
    construct happened to sort last. The first version of this driver did exactly
    that and shrank a 32-class index to 14 rows.
    """
    all_constructs = {e["construct_slug"] for e in entries}
    if set(needing) == all_constructs and len(selected) == len(entries):
        return [None]
    return sorted(needing)


# --------------------------------------------------------------------------
# The only writer
# --------------------------------------------------------------------------


def _write_text(path: Path, text: str, out_root: Path, dry_run: bool) -> Path:
    """Write one file, or refuse.

    Two refusals, both before the file is opened. A dry run raises, so the plan is
    printed by a code path with no way to leave a file behind. And every path is
    resolved under the output root through the renderer's own guard -- resolved
    rather than compared as text, because a `..` inside a path is a real path that
    text comparison accepts, and an agent on this pipeline destroyed a shared data
    directory that way.
    """
    if dry_run:
        raise AssertionError(
            f"refusing to write {path} during a dry run. A dry run prints the plan and writes "
            "nothing; every write in this module goes through this function, so this raise is "
            "what makes that structural rather than a promise.")
    resolved = assert_under_output_root(path, out_root)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(text)
    return resolved


# --------------------------------------------------------------------------
# Stage 5  the plan, printed
# --------------------------------------------------------------------------


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "not recorded"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def format_plan(plan: dict[str, Any], states: dict[str, dict[str, Any]],
                selected: list[dict[str, Any]], needing: dict[str, list[str]],
                out_root: Path, force: bool) -> list[str]:
    """Every dataset this run would touch, where it would go, and its state."""
    lines = [
        f"PLAN for {plan['lif_path']}",
        f"  output root      {out_root}",
        f"  construct table  {plan['resolution_route']}",
        f"  series in file   {len(plan['entries'])}",
        f"  selected         {len(selected)}",
        "",
        "  Group 4 and 5 of a panel filename -- magnification with um/px, and the display",
        "  range -- are settled at different times. Magnification and um/px are read from the",
        "  file and appear below. vmin and vmax are measured from pixels, so no filename is",
        "  printed here: inventing one would be a plausible wrong number.",
        "",
    ]
    by_construct: dict[str, list[dict[str, Any]]] = {}
    for entry in selected:
        by_construct.setdefault(entry["construct_slug"] or "unresolved", []).append(entry)

    for slug in sorted(by_construct):
        entries = by_construct[slug]
        work = needing.get(slug, [])
        verb = "RENDER" if work else "SKIP"
        lines.append(f"  {verb}  construct {slug}  ({len(entries)} dataset(s), "
                     f"{len(work)} needing work)")
        if entries and entries[0]["construct_name"]:
            lines.append(f"          tracker name {entries[0]['construct_name']!r} "
                         f"[T], resolved on tier {entries[0]['construct_tier']!r}")
        for entry in entries:
            state = states[entry["dataset_id"]]
            mark = "*" if entry["dataset_id"] in work else " "
            lines.append(
                f"        {mark} {state['state']:<10} {entry['dataset_id']}")
            lines.append(
                f"            series {entry['series_index']} {entry['series_name']!r} "
                f"[F]   m{float(entry['magnification']):07.3f}x [F]  "
                f"p{float(entry['pixel_size_um']):07.4f} um/px [F]")
            nominal = entry["magnification_from_name"]
            if nominal is not None and abs(float(nominal) - float(entry["magnification"])) > 1e-9:
                lines.append(
                    f"            the series name says {float(nominal):.3f}x [F] and the "
                    f"metadata says {float(entry['magnification']):.3f}x [F]. The metadata "
                    "decides; the name is a cross-check.")
            for role in ROLES:
                channel = entry["channels"][role]
                lines.append(
                    f"            {role}  class {channel['class_hash']} "
                    f"n={channel['class_n_members']}  {channel['verdict_planned']} [I]  "
                    f"exposure {_fmt(channel['exposure_ms'])} ms [F]")
            lines.append(f"            -> {out_root / entry['dataset_id']}/  "
                         f"({README_NAME}, {MANIFEST_NAME}, one PNG per channel)")
            lines.append(f"            {state['reason']}")
        lines.append("")

    if force:
        lines.append("  --force is set, so every selected dataset is re-rendered whatever its "
                     "state, and each is overwritten in place. Nothing is removed.")
    lines += [
        "  The renderer takes a construct filter and no finer one, so a construct with one",
        "  dataset needing work is re-rendered whole and its finished datasets are overwritten",
        "  with their own content.",
        "",
    ]
    return lines


# --------------------------------------------------------------------------
# Stage 6  INDEX.md
# --------------------------------------------------------------------------


def _verdicts_on_disk(directory: Path) -> dict[str, dict[str, str]]:
    """Read each channel's verdict and digest back off the panel filenames.

    Read back rather than remembered. The filename is the tree's contract, so the
    index reports what the files say and not what the run intended -- and the two
    disagreeing is exactly what the SUPERSEDED state is for.
    """
    out: dict[str, dict[str, str]] = {}
    if not directory.is_dir():
        return out
    for path in sorted(directory.glob("*.png")):
        parsed = parse_panel_filename(path.name)
        out[parsed["channel_role"]] = {
            "verdict": parsed["verdict"], "class8": parsed["class8"],
            "optics": parsed["optics"], "display": parsed["display"],
            "filename": path.name,
        }
    return out


def index_rows(plan: dict[str, Any], states: dict[str, dict[str, Any]],
               out_root: Path) -> list[dict[str, Any]]:
    """One row per dataset in the file, whatever this run rendered.

    Cumulative on purpose. `COMPARABILITY.csv` is written by the renderer and is
    scoped to the invocation that wrote it, so a run narrowed to one construct
    leaves it holding that construct. This is built from the whole `.lif` every
    time, whatever was rendered.
    """
    rows = []
    for entry in plan["entries"]:
        directory = out_root / entry["dataset_id"]
        on_disk = _verdicts_on_disk(directory)
        channels = {}
        for role in ROLES:
            planned = entry["channels"][role]
            actual = on_disk.get(role)
            verdict = actual["verdict"] if actual else "not rendered"
            siblings = [m for m in planned["class_members"] if m != entry["dataset_id"]]
            may_sit_beside = siblings if verdict == VERDICT_PAIR else []
            channels[role] = {
                "class_hash": planned["class_hash"],
                "class_n_members": planned["class_n_members"],
                "verdict": verdict,
                "verdict_planned": planned["verdict_planned"],
                "filename": actual["filename"] if actual else "",
                "class8_on_disk": actual["class8"] if actual else "",
                "may_sit_beside": may_sit_beside,
                "siblings_in_class": siblings,
                "exposure_ms": planned["exposure_ms"],
            }
        rows.append({
            "dataset_id": entry["dataset_id"],
            "construct_slug": entry["construct_slug"],
            "construct_name": entry["construct_name"],
            "construct_tier": entry["construct_tier"],
            "series_index": entry["series_index"],
            "series_name": entry["series_name"],
            "magnification": entry["magnification"],
            "magnification_from_name": entry["magnification_from_name"],
            "pixel_size_um": entry["pixel_size_um"],
            "numerical_aperture": entry["numerical_aperture"],
            "objective_name": entry["objective_name"],
            "state": states[entry["dataset_id"]]["state"],
            "channels": channels,
        })
    return rows


def assert_index_pairs_are_legal(rows: list[dict[str, Any]]) -> list[str]:
    """Run every may-sit-beside set the index prints through the renderer's checker.

    The index does not restate the pairing rule and does not judge. It builds the
    set it is about to print and hands it to `check_figure_set`, which raises on
    any set whose per-channel filenames are not byte-identical outside the
    dataset_id group. A claim the checker rejects never reaches the page.
    """
    by_filename = {}
    for row in rows:
        for role, channel in row["channels"].items():
            if channel["filename"]:
                by_filename[(row["dataset_id"], role)] = channel["filename"]

    checked = 0
    for row in rows:
        for role, channel in row["channels"].items():
            if not channel["may_sit_beside"] or not channel["filename"]:
                continue
            candidate = [channel["filename"]]
            for sibling in channel["may_sit_beside"]:
                name = by_filename.get((sibling, role))
                if name:
                    candidate.append(name)
            if len(candidate) < 2:
                continue
            check_figure_set(candidate)
            checked += 1
    return [f"  {checked} may-sit-beside set(s) passed check_figure_set"]


_TAG_TOKENS = tuple(TAG_LEGEND)


def assert_every_value_line_tagged(lines: list[str]) -> list[str]:
    """Every value the index states carries a provenance tag, in its row or its header.

    A line states a value when it is a table row holding a digit. It is covered
    when the row itself carries a tag, or when the header of the table it sits in
    declares one for that table -- a whole column of magnifications read from the
    same XML says `[F]` once in its header rather than sixty times.

    A row outside a table is covered by nothing, and a table whose header declares
    no tag covers none of its rows. Both are what the mutation tests drive: one
    strips the tags off a header, the other puts a value row where no header
    reaches it.

    A header is recognised by the `|---` separator that follows it, not by being
    the first row of a run. The first version of this function called any row after
    prose a header, which let a lone value row pass by being mistaken for one --
    found by the mutation test, which is the only reason the hole is not still here.
    """
    untagged = []
    header_tagged: bool | None = None
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            header_tagged = None  # a blank line or prose ends the table
            continue
        following = lines[number].strip() if number < len(lines) else ""
        if following.startswith("|---"):
            header_tagged = any(token in stripped for token in _TAG_TOKENS)
            continue  # a header row states no value of its own
        if stripped.startswith("|---"):
            continue
        if not any(character.isdigit() for character in stripped):
            continue
        if any(token in stripped for token in _TAG_TOKENS) or header_tagged:
            continue
        untagged.append(f"    line {number}: {stripped[:88]}")
    if untagged:
        raise AssertionError(
            f"{len(untagged)} index line(s) state a value with no provenance tag. Every emitted "
            "value says whether it was measured, read from the file, resolved through the "
            f"tracker, inferred or unconfirmed:\n" + "\n".join(untagged))
    return [f"  {len(lines)} index line(s) scanned; every value line carries a provenance tag"]


def build_index(plan: dict[str, Any], rows: list[dict[str, Any]],
                discovery: dict[str, Any], curation: dict[str, Any],
                summary: dict[str, Any], states: dict[str, dict[str, Any]],
                out_root: Path, command: str, timestamp: str,
                only_chosen: bool) -> str:
    """The cumulative index. Same facts as the per-dataset READMEs, no new ones."""
    lines: list[str] = [
        f"# {out_root.name}",
        "",
        f"Generated {timestamp} by `run_pipeline.py`. Every value carries a provenance tag.",
        "",
        "## Stop -- the pairing rule",
        "",
        "Two panels may sit side by side only if, per channel, their filenames are",
        "byte-identical outside the `dataset_id` group. `check_figure_set(filenames)` in",
        "`07_render_lif.py` is that rule and raises on any illegal set. A set spanning two",
        "channels must also carry one `dataset_id`, so one specimen's two channels may sit",
        "together -- one specimen in two channels, not a comparison -- while one specimen's",
        "fluorescence beside another specimen's brightfield is refused.",
        "",
        "That also refuses the PAIR plus one PAIR member's own brightfield, which looks like a",
        "legitimate three-panel figure. Filenames carry no layout, so the set is the same input",
        "whether that brightfield sits under the specimen it belongs to or centred under both,",
        "and centred under both it presents one embryo's morphology as the pair's. Check it as",
        "two calls instead: the two fluorescence panels on their own, then each fluorescence",
        "panel beside its own brightfield. Both pass, and together they cover every claim the",
        "three-panel arrangement makes.",
        "",
        "No acquisition class in this file holds two different constructs, so no comparison",
        "across constructs -- no ratio, no multiple, no ranking, no claim that one construct's",
        "signal exceeds another's -- is available from it, in either channel, at any",
        "magnification. The figure this batch was shot for is not assemblable from it. Locking",
        "fluorescence exposure across every arm in one session moves that from refused to",
        "available in one step.",
        "",
        "`human_reviewed: false` everywhere in this tree. Nothing here has been reviewed by a",
        f"person, and the acquisition-key allowlist signature is `{ALLOWLIST_SIGNED_BY}`.",
        "",
        "## Provenance tags",
        "",
        "| tag | meaning |",
        "|---|---|",
    ]
    for tag, meaning in TAG_LEGEND.items():
        lines.append(f"| `{tag}` | {meaning} |")

    lines += [
        "",
        "### Why five tags and not two: the lateral calibration",
        "",
        "One number, three provenances, and the one that came from a file is the wrong one.",
        "",
        "| source | value | tag | note |",
        "|---|---|---|---|",
    ]
    for source, value, tag, note in LATERAL_CALIBRATION_EXAMPLE:
        lines.append(f"| {source} | {value} | `{tag}` | {note} |")

    lines += [
        "",
        "## Datasets",
        "",
        f"{len(rows)} dataset(s) from `{plan['lif_path'].name}`, one directory each. Every",
        "magnification and um/px below is read from the Leica XML, per series: the series name",
        "is nominal and disagrees with the file.",
        "",
        "| dataset | construct | series | mag [F] | um/px [F] | state [M] | BF | FP |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        bf = row["channels"][ROLE_BF]
        fp = row["channels"][ROLE_FP]
        lines.append(
            f"| `{row['dataset_id']}` | `{row['construct_slug']}` | "
            f"{row['series_index']} `{row['series_name']}` | "
            f"{float(row['magnification']):.3f}x | {float(row['pixel_size_um']):.4f} | "
            f"{row['state']} | {bf['verdict']} `{bf['class_hash']}` | "
            f"{fp['verdict']} `{fp['class_hash']}` |")

    lines += [
        "",
        "## Which datasets may sit beside which",
        "",
        "Derived from the acquisition class, not from judgement. A dataset appears in another's",
        "row only when both panels carry `PAIR` in the same class, which means the two filenames",
        "already differ in the `dataset_id` group alone. Every set below was passed through",
        "`check_figure_set` before this file was written.",
        "",
        "| dataset | channel | verdict [M] | class [I] | may sit beside [I] | "
        "other members of the class [I] |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        for role in ROLES:
            channel = row["channels"][role]
            beside = ", ".join(f"`{m}`" for m in channel["may_sit_beside"]) or "none"
            others = ", ".join(f"`{m}`" for m in channel["siblings_in_class"]) or "none"
            lines.append(
                f"| `{row['dataset_id']}` | {role} | {channel['verdict']} | "
                f"`{channel['class_hash']}` (n={channel['class_n_members']}) | {beside} | "
                f"{others} |")

    lines += [
        "",
        "A class member that is not in the may-sit-beside column shares an acquisition class and",
        "still may not be placed beside its sibling: either a gate refused the class, or the",
        "channel is brightfield, which is a locator and never carries `PAIR`.",
        "",
        "## The curated manifest",
        "",
        f"Read from `{curation['path']}` [T].",
    ]
    if curation["present"]:
        lines += [
            f"{curation['n_rows']} row(s), {curation['bytes']} bytes, modified "
            f"{curation['modified_utc']} [M].",
            "",
            "The manifest's own wording is not quoted. Its `gfp_evidence` column takes a value",
            "that is an absolute call about the specimen and its role column takes a value this",
            "tree may not assert, so each code is translated through a reviewed table before it",
            "is emitted, and `check_vocabulary` runs over this finished file. The count is the",
            "operator's by-eye number, reported as a tracker observation and nothing else: this",
            "file holds no fluorescence-negative specimen in either exposure group, so the",
            "autofluorescence floor is unmeasured and no absolute call is available here.",
            "",
            "The table lists every construct the manifest records for this date, which can",
            "include one with no series in this `.lif`. Match it against the dataset table above",
            "before reading a row as being about a panel here.",
            "",
            "| construct | chosen [T] | evidence, translated [T] | by-eye count [T] | "
            "needs a human [T] |",
            "|---|---|---|---|---|",
        ]
        for slug in sorted(summary):
            info = summary[slug]
            lines.append(
                f"| `{slug}` | {info['chosen'] or 'not recorded'} | `{info['evidence']}` | "
                f"{info['scored_count'] or 'not recorded'} | "
                f"{info['needs_human_decision'] or 'not recorded'} |")
        lines += [
            "",
            f"Columns never emitted from that file, whatever it says: "
            f"{', '.join('`' + c + '`' for c in NEVER_EMITTED_CURATION_COLUMNS)}. The tracker "
            "does not confirm which arm a construct is and this project had them the wrong way "
            "round once.",
        ]
        if only_chosen:
            kept = sorted(chosen_slugs(summary))
            held = sorted(set(summary) - set(kept))
            lines += [
                "",
                f"`--only-chosen` was set for this run. Kept: {', '.join('`' + s + '`' for s in kept) or 'none'}. "
                f"Held back: {', '.join('`' + s + '`' for s in held) or 'none'}.",
            ]
    else:
        lines += ["", "**The manifest is absent.** The run stops without it, because every"
                      " construct slug would otherwise resolve off a series-name token instead of"
                      " the tracker."]

    lines += [
        "",
        "## Discovery",
        "",
        f"{discovery['rule']}",
        "",
        "| source kind | n [M] | in this tree |",
        "|---|---|---|",
        f"| `lif_series` | {len(discovery['in_scope'])} | rendered |",
        f"| `mm_ometiff` | {len(discovery['micromanager'])} | out of scope, see below |",
        f"| `edited_tiff` | {len(discovery['exported'])} | excluded, provenance only |",
    ]
    if discovery["other"]:
        lines.append(f"| other | {len(discovery['other'])} | not recognised, named on stdout |")

    lines += [
        "",
        "### The exported RGB TIFFs",
        "",
        f"{len(discovery['exported'])} discovered. {EDITED_OUT_OF_SCOPE}",
        "",
        "### The Micro-Manager data is out of scope for this driver",
        "",
    ]
    if discovery["micromanager"]:
        lines.append(f"{len(discovery['micromanager'])} Micro-Manager record(s) were discovered "
                     "and none is rendered into this tree:")
        lines.append("")
        for record in discovery["micromanager"]:
            lines.append(f"- `{record['dataset_id_provisional']}` "
                         f"({record.get('position') or 'no position'}) "
                         f"`{Path(str(record['path'])).name}`")
        lines += [
            "",
            "Four reasons, each measured from the files rather than assumed:",
            "",
            "| reason | measurement | tag |",
            "|---|---|---|",
        ]
        for title, detail, tag in MM_OUT_OF_SCOPE:
            lines.append(f"| {title} | {detail} | `{tag}` |")
        lines += [
            "",
            MM_RENDERER,
            "",
            "Supporting it here would take all four of these, which together change this tree's",
            "contract and are therefore a human decision and not a flag:",
            "",
        ]
        for item in MM_WHAT_SUPPORT_WOULD_TAKE:
            lines.append(f"- {item}")
    else:
        lines += [
            "No Micro-Manager record was discovered under the raw root walked by this run, so",
            "the refusal did not apply to anything. It still holds: that data has no acquisition",
            "class key here, it is a z-stack rather than a plane, its dataset id is not unique",
            f"across stage positions, and its um/px is inferred rather than read. {MM_RENDERER}",
        ]

    lines += [
        "",
        "## Resume",
        "",
        "A dataset is skipped only when it is COMPLETE, which means its `panel_metadata.json`",
        "reads the schema this driver expects, its README is there, every panel it lists is on",
        "disk, both channels are present, and every panel's class digest matches the one derived",
        "from the `.lif` this run. Anything else is re-rendered.",
        "",
        "| state | meaning [I] |",
        "|---|---|",
        f"| `{STATE_MISSING}` | no `{MANIFEST_NAME}` |",
        f"| `{STATE_INCOMPLETE}` | a listed panel, a channel or the README is absent |",
        "| `SUPERSEDED` | a panel's class digest, or the manifest schema, is not what this run "
        "derives. Output from superseded code or a superseded file. Re-rendered and named, "
        "never removed. Named SUPERSEDED and not STALE because 07_render_lif.py already prints "
        "STALE for a panel with no row in its own invocation, which is a different thing |",
        f"| `{STATE_COMPLETE}` | skipped |",
        "",
        "| state | datasets [M] |",
        "|---|---|",
    ]
    counts = Counter(state["state"] for state in states.values())
    for state in (STATE_COMPLETE, STATE_MISSING, STATE_INCOMPLETE, STATE_SUPERSEDED):
        lines.append(f"| `{state}` | {counts.get(state, 0)} |")

    lines += [
        "",
        "## Two limits of this tree",
        "",
        "`COMPARABILITY.csv` and `COMPARABILITY.md` are written by `07_render_lif.py` and are",
        "scoped to the selection of the invocation that wrote them. An unfiltered run invokes the",
        "renderer once for the whole file so those two stay cumulative; a run narrowed by",
        "`--construct` or `--only-chosen` leaves them holding that narrower scope, and the run",
        "says so on stdout. This file is rebuilt from every series in the `.lif` every run.",
        "",
        "Each per-dataset `README.md` reproduces itself with the renderer's command, because the",
        "renderer writes its own name into that section. The driver command below produces the",
        "same panels.",
        "",
        "## Reproduce",
        "",
        "```",
        command,
        "```",
        "",
        f"- raw root: `{discovery['roots'][0].parent if len(discovery['roots']) > 1 else discovery['roots'][0]}`",
        f"- source: `{plan['lif_path']}`",
        f"- output root: `{out_root}`",
        f"- construct table: `{plan['resolution_route']}`",
        f"- tracker: `{plan['tracker_path']}`",
        f"- run: {timestamp}",
        "- no file was deleted. Overwriting this pipeline's own output is the only mutation it",
        "  performs, a stale file is named on stdout and left where it is, and self-tests assert",
        "  that no deletion call exists in either module. This filesystem has no snapshots and",
        "  no trash.",
        f"- every write resolved under `{out_root}` before the file was opened.",
        "",
    ]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Self-tests
# --------------------------------------------------------------------------
#
# Each one drives a mutated input through a check and requires the check to go
# red, then drives the honest input and requires it to pass. A check that cannot
# fail is worse than no check.
#
# Banned literals are assembled from fragments, so this source contains none of
# the tokens its scanners look for. A scanner that has to skip the line holding
# its own pattern list is one edit away from skipping a real hit.


def _entry(dataset: str = "20260810_x_a", bf: str = "aaaaaaa1", fp: str = "bbbbbbb2",
           **overrides: Any) -> dict[str, Any]:
    entry = {
        "dataset_id": dataset,
        "series_index": 0,
        "series_name": "a",
        "construct_slug": "x",
        "construct_name": "construct x",
        "construct_tier": "alias",
        "magnification": 2.411,
        "magnification_from_name": None,
        "pixel_size_um": 2.6711,
        "numerical_aperture": 0.138989,
        "objective_name": "2x/0.14",
        "shape": (2, 2048, 2048),
        "n_z": 1,
        "class_hash": {ROLE_BF: bf, ROLE_FP: fp},
        "channels": {
            role: {"class_hash": {ROLE_BF: bf, ROLE_FP: fp}[role], "class_n_members": 1,
                   "class_members": [dataset], "verdict_planned": VERDICT_SOLO,
                   "verdict_basis": "one member", "exposure_ms": 171.84,
                   "emission_nm": 525.0, "fluo_cube": "ET GFP"}
            for role in ROLES
        },
        "source_lif": "x.lif",
        "identity_warnings": [],
    }
    entry.update(overrides)
    return entry


def _panel(dataset: str, role: str, verdict: str, class8: str) -> str:
    return _render.panel_filename(verdict, class8, dataset, role, 2.411, 2.6711, 1642, 3142)


def _manifest(dataset: str, panels: list[tuple[str, str, str]]) -> dict[str, Any]:
    return {
        "schema": EXPECTED_MANIFEST_SCHEMA,
        "generated_utc": "2026-08-17T00:00:00Z",
        "panels": [{"filename": _panel(dataset, role, verdict, class8),
                    "channel_role": role, "verdict": verdict}
                   for role, verdict, class8 in panels],
    }


def test_raw_subtree_selection() -> list[str]:
    """Both branches of the subtree rule, and the reason each gives."""
    out = []
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "raw").mkdir()
        (root / "raw_lif").mkdir()
        (root / "figures").mkdir()
        chosen = raw_subtrees(root)
        names = [p.name for p in chosen["roots"]]
        if names != ["raw", "raw_lif"]:
            raise AssertionError(f"expected the two raw subtrees, got {names}")
        if "figures" in chosen["rule"] is False:
            raise AssertionError("the rule does not say why the base is not walked")
        out.append(f"  base with raw/ and raw_lif/ -> {names}, figures/ not walked")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        chosen = raw_subtrees(root)
        if chosen["roots"] != [root]:
            raise AssertionError(f"expected the root itself, got {chosen['roots']}")
        out.append("  a root with neither subtree -> the root itself, and the rule says so")
    return out


def test_render_selection_refuses_everything_but_lif() -> list[str]:
    """Mutation: a record this driver does not render reaches the selection."""
    out = []
    honest = [{"source_kind": IN_SCOPE_SOURCE_KIND, "path": Path("a.lif")}]
    assert_render_selection(honest)
    out.append("  a selection of Leica series passes")
    for kind in ("mm_ometiff", "edited_tiff", "something_new"):
        mutated = honest + [{"source_kind": kind, "path": Path(f"b_{kind}.tif")}]
        try:
            assert_render_selection(mutated)
        except AssertionError as error:
            if kind not in str(error):
                raise AssertionError(f"the refusal does not name {kind}") from error
            out.append(f"  a {kind} record refused: {str(error).splitlines()[0][:64]}")
        else:
            raise AssertionError(f"a {kind} record reached the renderer without a raise")
    return out


def test_dataset_state_branches() -> list[str]:
    """Every state, each reached by mutating one field of an honest input."""
    out = []
    dataset = "20260810_x_a"
    entry = _entry(dataset)
    panels = [(ROLE_BF, VERDICT_SOLO, "aaaaaaa1"), (ROLE_FP, VERDICT_SOLO, "bbbbbbb2")]
    manifest = _manifest(dataset, panels)
    present = {README_NAME, MANIFEST_NAME} | {p["filename"] for p in manifest["panels"]}

    state = dataset_state(entry, manifest, present)
    if state["state"] != STATE_COMPLETE:
        raise AssertionError(f"the honest input is {state['state']}, not COMPLETE: {state}")
    out.append(f"  honest input -> {STATE_COMPLETE}")

    if dataset_state(entry, None, present)["state"] != STATE_MISSING:
        raise AssertionError("a directory with no manifest is not MISSING")
    out.append(f"  no {MANIFEST_NAME} -> {STATE_MISSING}")

    thinned = present - {manifest["panels"][0]["filename"]}
    got = dataset_state(entry, manifest, thinned)
    if got["state"] != STATE_INCOMPLETE:
        raise AssertionError(f"a listed panel absent from disk reads {got['state']}")
    out.append(f"  a listed panel not on disk -> {STATE_INCOMPLETE}: {got['reason'][:52]}")

    got = dataset_state(entry, manifest, present - {README_NAME})
    if got["state"] != STATE_INCOMPLETE:
        raise AssertionError(f"a missing README reads {got['state']}")
    out.append(f"  no {README_NAME} -> {STATE_INCOMPLETE}")

    one_channel = _manifest(dataset, panels[:1])
    got = dataset_state(entry, one_channel,
                        {README_NAME, MANIFEST_NAME, one_channel["panels"][0]["filename"]})
    if got["state"] != STATE_INCOMPLETE:
        raise AssertionError(f"a manifest listing one channel reads {got['state']}")
    out.append(f"  only one channel listed -> {STATE_INCOMPLETE}")

    drifted = _entry(dataset, fp="cccccccc")
    got = dataset_state(drifted, manifest, present)
    if got["state"] != STATE_SUPERSEDED:
        raise AssertionError(f"a digest that no longer matches reads {got['state']}")
    if "bbbbbbb2" not in got["reason"] or "cccccccc" not in got["reason"]:
        raise AssertionError(f"the SUPERSEDED reason names neither digest: {got['reason']}")
    out.append(f"  the derived class digest changed -> {STATE_SUPERSEDED}: {got['reason'][:60]}")

    old_schema = dict(manifest, schema="lif_panel_metadata_v0")
    got = dataset_state(entry, old_schema, present)
    if got["state"] != STATE_SUPERSEDED:
        raise AssertionError(f"an older manifest schema reads {got['state']}")
    out.append(f"  an older manifest schema -> {STATE_SUPERSEDED}")
    return out


def test_skip_set_is_exactly_the_work() -> list[str]:
    """Mutation: flip one dataset's state and watch its construct enter the render set."""
    out = []
    entries = [_entry("20260810_x_a", **{"construct_slug": "x"}),
               _entry("20260810_y_b", **{"construct_slug": "y"})]
    complete = {e["dataset_id"]: {"state": STATE_COMPLETE, "construct_slug": e["construct_slug"]}
                for e in entries}
    if constructs_needing_work(entries, complete, force=False) != {}:
        raise AssertionError("a fully complete plan still asked for work")
    out.append("  every dataset COMPLETE -> nothing is rendered")

    for state in STATES_NEEDING_WORK:
        mutated = dict(complete)
        mutated["20260810_y_b"] = {"state": state, "construct_slug": "y"}
        needing = constructs_needing_work(entries, mutated, force=False)
        if needing != {"y": ["20260810_y_b"]}:
            raise AssertionError(f"{state} produced {needing}, not construct y alone")
        out.append(f"  one dataset {state} -> exactly construct y")

    forced = constructs_needing_work(entries, complete, force=True)
    if sorted(forced) != ["x", "y"]:
        raise AssertionError(f"--force produced {forced}")
    out.append("  --force -> every construct, whatever the state")
    return out


def test_dry_run_cannot_write() -> list[str]:
    """The only writer refuses during a dry run, so no dry-run path can leave a file."""
    out = []
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        target = root / "sub" / "a.md"
        try:
            _write_text(target, "x", root, dry_run=True)
        except AssertionError as error:
            if "dry run" not in str(error):
                raise AssertionError(f"the refusal is not about the dry run: {error}") from error
        else:
            raise AssertionError("a dry run wrote a file")
        if list(root.rglob("*")):
            raise AssertionError(f"the dry run left {list(root.rglob('*'))} behind")
        out.append("  dry_run=True raises and leaves the directory empty")

        written = _write_text(target, "x", root, dry_run=False)
        if written.read_text() != "x":
            raise AssertionError("the honest write did not land")
        out.append("  dry_run=False writes, so the refusal is not the only behaviour")
    return out


def test_write_confinement() -> list[str]:
    """Mutation: a path that resolves outside the output root, through a `..`."""
    out = []
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary) / "post-processed"
        root.mkdir()
        for escape in (root / ".." / "escape.md", Path(temporary) / "escape.md"):
            try:
                _write_text(escape, "x", root, dry_run=False)
            except AssertionError as error:
                if "outside the output root" not in str(error):
                    raise AssertionError(f"the wrong refusal: {error}") from error
            else:
                raise AssertionError(f"{escape} was written outside the output root")
        if list(Path(temporary).glob("escape.md")):
            raise AssertionError("an escaping write landed anyway")
        out.append("  a `..` path and an absolute sibling path both refused, resolved not compared")
        inside = _write_text(root / "a" / "b.md", "x", root, dry_run=False)
        if not inside.exists():
            raise AssertionError("a legitimate nested write was refused")
        out.append("  a nested path under the output root is written")
    return out


def test_raw_tree_output_is_refused() -> list[str]:
    """Mutation: an output root inside a read-only input tree, driven through main().

    This driver's guard was `out_root.name in RAW_SUBTREE_NAMES`, which reads the
    last path component only, so `--out-root <base>/raw_lif` refused and
    `--out-root <base>/raw_lif/2026-08-10_thunder` was accepted. It also never
    compared the output root against the raw root it was handed. Measured on a
    fake tree: the accepted form wrote 8 panels, 4 READMEs, 4 manifests and both
    COMPARABILITY files into an input tree, from one typo.

    The guard itself lives in the renderer and its branches are tested there. This
    drives `main()`, because a correct guard the entry point does not call is not a
    guard -- which is how this file came to have the weaker of the two copies.

    Every path is under a FAKE raw tree in a temporary directory. The real one is
    what the guard protects; pointing a test at it to prove the point would be the
    accident the guard exists to prevent.
    """
    import contextlib
    import io
    import tempfile
    lines = []
    with tempfile.TemporaryDirectory() as temporary:
        fake = Path(temporary) / "agenticCRE-validation-fake"
        (fake / "raw" / "20260810").mkdir(parents=True)
        (fake / "raw_lif" / "2026-08-10_thunder").mkdir(parents=True)
        (fake / "post-processed").mkdir(parents=True)

        for out_root, why in (
            (fake / "raw_lif" / "2026-08-10_thunder", "the reproduced bypass, one component deep"),
            (fake / "raw_lif" / "2026-08-10_thunder" / "panels", "two components deep"),
            (fake / "raw_lif", "the subtree itself"),
            (fake / "raw" / "20260810", "a dated directory inside raw/"),
        ):
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                code = main(["--raw-root", str(fake), "--out-root", str(out_root), "--dry-run"])
            printed = captured.getvalue()
            if code != 2 or "refusing to write into" not in printed:
                raise AssertionError(
                    f"main() returned {code} for {out_root} ({why}) and printed "
                    f"{printed.strip()[:120]!r}. That path resolves inside a read-only input tree."
                )
            lines.append(f"  refused by main(): {why}")

        written = sorted(p.name for p in fake.rglob("*") if p.is_file())
        if written:
            raise AssertionError(f"the refused runs left {written} behind under the fake raw tree")
        lines.append("  nothing written anywhere under the fake raw tree")

        # The legitimate output root gets past the guard. It stops later, on the
        # absent curated manifest, which is a different refusal with a different
        # message -- so the guard is not what is refusing everything.
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            code = main(["--raw-root", str(fake), "--out-root", str(fake / "post-processed"),
                         "--dry-run"])
        printed = captured.getvalue()
        if "refusing to write into" in printed:
            raise AssertionError(
                f"main() refused the legitimate output root {fake / 'post-processed'}: "
                f"{printed.strip()[:160]!r}"
            )
        if "the curated manifest is absent" not in printed:
            raise AssertionError(
                f"the legitimate root did not reach stage A; main() printed {printed[:200]!r}"
            )
        lines.append("  allowed by main(): <base>/post-processed, which then stops on stage A")
    return lines


def test_no_deletion_in_this_source() -> list[str]:
    """R25 over this module, and the scanner driven red on a mutated source."""
    source = Path(__file__).read_text()
    found = scan_source_for_deletion(source)
    if found:
        raise AssertionError(f"this module contains deletion call(s): {found}")
    token = "".join(("sh", "util.rm", "tree"))
    mutated = source + f"\n{token}(x)\n"
    if not scan_source_for_deletion(mutated):
        raise AssertionError("the deletion scanner did not fire on a mutated source, so a clean "
                             "result from it proves nothing")
    return [f"  {len(source)} characters scanned, no deletion call",
            f"  the scanner fires on a source carrying {token!r}, so the clean result means "
            "something"]


def test_curation_translation_does_work() -> list[str]:
    """The manifest's own words fail the vocabulary rule; the translated ones pass."""
    out = []
    raw_code = "".join(("posi", "tive"))
    try:
        check_vocabulary({"untranslated gfp_evidence": raw_code})
    except AssertionError:
        out.append("  the manifest's own evidence code fails check_vocabulary, as it must")
    else:
        raise AssertionError("the manifest's evidence code passed the vocabulary rule, so the "
                             "translation table is decoration")

    translated = {f"EVIDENCE_TRANSLATION[{key!r}]": value
                  for key, value in EVIDENCE_TRANSLATION.items()}
    check_vocabulary(translated)
    if EVIDENCE_TRANSLATION[raw_code] == raw_code:
        raise AssertionError(f"{raw_code!r} translates to itself")
    out.append(f"  all {len(EVIDENCE_TRANSLATION)} translated values pass check_vocabulary")

    rows = [{"block_kind": "obs", "date": "2026-08-10", "construct_slug": "x",
             "gfp_evidence": raw_code, "n_gfp_value": "12", "chosen": "true",
             "needs_human_decision": "False", "construct_name": "construct x"}]
    summary = curation_summary(rows, "20260810")
    check_vocabulary({"summary": json.dumps(summary)})
    if summary["x"]["evidence"] == raw_code:
        raise AssertionError("curation_summary emitted the untranslated code")
    if summary["x"]["scored_count"] != "12":
        raise AssertionError("the by-eye count did not survive translation")
    out.append(f"  curation_summary maps it to {summary['x']['evidence']!r} and keeps the count")

    try:
        curation_summary([dict(rows[0], gfp_evidence="a_code_nobody_reviewed")], "20260810")
    except AssertionError as error:
        if "a_code_nobody_reviewed" not in str(error):
            raise AssertionError("the refusal does not name the code") from error
        out.append("  an unrecognised evidence code stops the run and is named")
    else:
        raise AssertionError("an unrecognised evidence code passed through untranslated")
    return out


def test_never_emitted_columns_would_fail() -> list[str]:
    """The columns this driver refuses to emit are refusable: they fail the rule."""
    role_value = "".join(("nega", "tive_con", "trol"))
    try:
        check_vocabulary({"curation role column": role_value})
    except AssertionError:
        pass
    else:
        raise AssertionError("the manifest's role value passed the vocabulary rule, so leaving "
                             "the column out is not what protects the index")
    if "role" not in NEVER_EMITTED_CURATION_COLUMNS:
        raise AssertionError("the role column is not on the never-emitted list")
    return [f"  the role column's own value fails check_vocabulary, and the column is on the "
            f"never-emitted list ({len(NEVER_EMITTED_CURATION_COLUMNS)} entries)"]


def _index_fixture(micromanager: int = 1) -> dict[str, Any]:
    dataset_a, dataset_b = "20260810_x_a", "20260810_x_b"
    entries = []
    for dataset in (dataset_a, dataset_b):
        entry = _entry(dataset)
        for role in ROLES:
            entry["channels"][role]["class_n_members"] = 2
            entry["channels"][role]["class_members"] = [dataset_a, dataset_b]
        entries.append(entry)
    plan = {"entries": entries, "lif_path": Path("/x/y.lif"), "resolution_route": "route",
            "tracker_path": "/x/t.xlsx"}
    discovery = {
        "rule": "walked raw and raw_lif",
        "roots": [Path("/x/raw"), Path("/x/raw_lif")],
        "in_scope": [{"source_kind": IN_SCOPE_SOURCE_KIND}] * 2,
        "micromanager": [{"dataset_id_provisional": "20260810_t_e3", "position": "Pos0",
                          "path": Path("/x/raw/a.ome.tif")}] * micromanager,
        "exported": [{"source_kind": "edited_tiff"}],
        "other": [],
    }
    curation = {"present": True, "path": "/x/curation.csv", "n_rows": 1, "bytes": 10,
                "modified_utc": "2026-08-17T00:00:00Z"}
    summary = {"x": {"construct_slug": "x", "construct_name": "construct x", "chosen": "true",
                     "evidence": EVIDENCE_TRANSLATION["positive"], "scored_count": "12",
                     "scored_count_raw": "12", "needs_human_decision": "False",
                     "date": "2026-08-10"}}
    states = {dataset_a: {"state": STATE_COMPLETE}, dataset_b: {"state": STATE_COMPLETE}}
    return {"plan": plan, "discovery": discovery, "curation": curation, "summary": summary,
            "states": states}


def test_index_passes_its_own_checks() -> list[str]:
    """The index is scanned for banned vocabulary and for untagged values, and both can fail."""
    out = []
    fixture = _index_fixture()
    rows = [{
        "dataset_id": entry["dataset_id"], "construct_slug": "x", "construct_name": "construct x",
        "construct_tier": "alias", "series_index": 0, "series_name": "a",
        "magnification": 2.411, "magnification_from_name": None, "pixel_size_um": 2.6711,
        "numerical_aperture": 0.138989, "objective_name": "2x/0.14", "state": STATE_COMPLETE,
        "channels": {role: {"class_hash": entry["class_hash"][role], "class_n_members": 2,
                            "verdict": VERDICT_SOLO, "verdict_planned": VERDICT_SOLO,
                            "filename": "", "class8_on_disk": "", "may_sit_beside": [],
                            "siblings_in_class": [], "exposure_ms": 171.84}
                     for role in ROLES},
    } for entry in fixture["plan"]["entries"]]

    text = build_index(fixture["plan"], rows, fixture["discovery"], fixture["curation"],
                       fixture["summary"], fixture["states"], Path("/x/post-processed"),
                       "cmd", "2026-08-17T00:00:00Z", only_chosen=True)
    check_vocabulary({INDEX_NAME: text})
    lines = text.splitlines()
    assert_every_value_line_tagged(lines)
    out.append(f"  a {len(lines)}-line index passes check_vocabulary and the tag scan")

    banned = "".join(("des", "ign"))
    try:
        check_vocabulary({INDEX_NAME: text + f"\nthe {banned} arm is brighter\n"})
    except AssertionError:
        out.append(f"  the vocabulary scan fires on an index carrying {banned!r}")
    else:
        raise AssertionError("the vocabulary scan passed an index with a role word in it")

    try:
        assert_every_value_line_tagged(lines + ["", "| a value | 1.234 | no tag |"])
    except AssertionError as error:
        if "1.234" not in str(error):
            raise AssertionError("the tag scan does not name the offending line") from error
        out.append("  the tag scan fires on a value row that no table header reaches")
    else:
        raise AssertionError("an untagged value row passed the tag scan")

    # The header path is load-bearing, so strip the tags off one header and require
    # the rows it was covering to be named. Without this the header exemption would
    # be a hole nothing tests.
    header = next(line for line in lines if line.startswith("| dataset | construct |"))
    stripped_header = header
    for token in _TAG_TOKENS:
        stripped_header = stripped_header.replace(f" {token}", "")
    if stripped_header == header:
        raise AssertionError(f"the datasets header carries no tag to strip: {header}")
    try:
        assert_every_value_line_tagged(
            [stripped_header if line == header else line for line in lines])
    except AssertionError as error:
        if rows[0]["dataset_id"] not in str(error):
            raise AssertionError("stripping the header's tags did not name its rows") from error
        out.append("  stripping the tags off a table header names every row it was covering")
    else:
        raise AssertionError("a table header with no tag still covered its value rows")
    return out


def test_micromanager_refusal_is_loud() -> list[str]:
    """Both branches: the refusal names every record, and says so when there are none."""
    out = []
    for count in (1, 0):
        fixture = _index_fixture(micromanager=count)
        text = build_index(fixture["plan"], [], fixture["discovery"], fixture["curation"],
                           fixture["summary"], fixture["states"], Path("/x/post-processed"),
                           "cmd", "2026-08-17T00:00:00Z", only_chosen=False)
        if "out of scope for this driver" not in text:
            raise AssertionError(f"the index with {count} record(s) omits the refusal heading")
        if count:
            if "20260810_t_e3" not in text:
                raise AssertionError("the refusal does not name the discovered record")
            for title, _detail, _tag in MM_OUT_OF_SCOPE:
                if title not in text:
                    raise AssertionError(f"the refusal omits the reason {title!r}")
            out.append(f"  with {count} record: named, plus all {len(MM_OUT_OF_SCOPE)} reasons "
                       f"and what support would take")
        else:
            if "No Micro-Manager record was discovered" not in text:
                raise AssertionError("with none discovered the index does not say so")
            out.append("  with none discovered: says so, and the refusal still holds")
        check_vocabulary({INDEX_NAME: text})
    return out


def test_index_pair_claims_go_through_the_checker() -> list[str]:
    """Mutation: claim two panels of different classes as siblings, and watch it raise."""
    out = []
    a, b, c = "20260810_x_a", "20260810_x_b", "20260810_x_c"
    legal = [
        {"dataset_id": a, "channels": {ROLE_FP: {
            "filename": _panel(a, ROLE_FP, VERDICT_PAIR, "aaaaaaa1"),
            "may_sit_beside": [b], "siblings_in_class": [b]}}},
        {"dataset_id": b, "channels": {ROLE_FP: {
            "filename": _panel(b, ROLE_FP, VERDICT_PAIR, "aaaaaaa1"),
            "may_sit_beside": [a], "siblings_in_class": [a]}}},
    ]
    out += assert_index_pairs_are_legal(legal)

    illegal = [dict(legal[0]), {"dataset_id": c, "channels": {ROLE_FP: {
        "filename": _panel(c, ROLE_FP, VERDICT_PAIR, "dddddddd"),
        "may_sit_beside": [a], "siblings_in_class": [a]}}}]
    illegal[0] = {"dataset_id": a, "channels": {ROLE_FP: {
        "filename": _panel(a, ROLE_FP, VERDICT_PAIR, "aaaaaaa1"),
        "may_sit_beside": [c], "siblings_in_class": [c]}}}
    try:
        assert_index_pairs_are_legal(illegal)
    except AssertionError as error:
        if "byte-identical" not in str(error):
            raise AssertionError(f"the wrong refusal: {error}") from error
        out.append("  a claim across two classes refused by check_figure_set, not by this module")
    else:
        raise AssertionError("the index claimed a pair the checker rejects")
    return out


def test_calibration_example_keeps_the_two_apart() -> list[str]:
    """The worked example prints both values with different tags and does not reconcile them."""
    tags = {tag for _s, _v, tag, _n in LATERAL_CALIBRATION_EXAMPLE}
    if "[F]" not in tags or "[I]" not in tags:
        raise AssertionError(f"the example does not carry both [F] and [I]: {tags}")
    values = {value for _s, value, _t, _n in LATERAL_CALIBRATION_EXAMPLE}
    stale = [v for v in values if "0.14" in v]
    inferred = [v for v in values if "0.73" in v]
    if not stale or not inferred:
        raise AssertionError(f"the example is missing one of the two values: {values}")
    if "+/-" not in inferred[0]:
        raise AssertionError("the inferred value is printed without its uncertainty")
    joined = " ".join(note for *_x, note in LATERAL_CALIBRATION_EXAMPLE)
    if "0.7310" not in joined:
        raise AssertionError("the example does not record that the two modules in this tree "
                             "quote the calibration to different precision")
    return [f"  {stale[0]} tagged [F] against {inferred[0]} tagged [I], the disagreement between "
            "0.73 and 0.7310 recorded rather than averaged"]


def test_plan_admits_what_it_cannot_know() -> list[str]:
    """A dry-run plan never prints a filename, because vmin and vmax are not known yet."""
    out = []
    entry = _entry()
    entry["channels"][ROLE_FP]["class_n_members"] = 2
    entry["channels"][ROLE_FP]["verdict_planned"] = f"{VERDICT_PAIR} or {VERDICT_REFUSED}"
    plan = {"lif_path": Path("/x/y.lif"), "entries": [entry], "resolution_route": "route"}
    states = {entry["dataset_id"]: {"state": STATE_MISSING, "reason": "no manifest"}}
    lines = format_plan(plan, states, [entry], {"x": [entry["dataset_id"]]},
                        Path("/x/post-processed"), force=False)
    text = "\n".join(lines)
    if ".png" in text:
        raise AssertionError("the plan printed a panel filename it cannot know yet")
    if f"{VERDICT_PAIR} or {VERDICT_REFUSED}" not in text:
        raise AssertionError("the plan resolved a verdict the gates have not decided")
    out.append("  no .png name in the plan, and the undecided verdict is printed as undecided")
    if "one PNG per channel" not in text:
        raise AssertionError("the plan does not say what would be written")
    out.append("  the plan still names the directory and what would land in it")
    return out


def test_render_invocations() -> list[str]:
    """The whole file goes in one invocation; anything narrower goes one per construct.

    The bug this pins was measured: looping per construct over an unfiltered run
    left `COMPARABILITY.csv` holding the construct that sorted last, 14 class rows
    where the file has 32.
    """
    out = []
    entries = [_entry("d_x1", **{"construct_slug": "x"}), _entry("d_x2", **{"construct_slug": "x"}),
               _entry("d_y1", **{"construct_slug": "y"}), _entry("d_z1", **{"construct_slug": "z"})]
    everything = {"x": ["d_x1", "d_x2"], "y": ["d_y1"], "z": ["d_z1"]}
    got = render_invocations(everything, entries, entries)
    if got != [None]:
        raise AssertionError(f"the whole file produced {got}, not one unfiltered invocation")
    out.append("  every construct needing work and nothing filtered -> one invocation, no filter")

    narrowed = [e for e in entries if e["construct_slug"] == "x"]
    got = render_invocations({"x": ["d_x1", "d_x2"]}, narrowed, entries)
    if got != ["x"]:
        raise AssertionError(f"a --construct run produced {got}")
    out.append("  a run narrowed to one construct -> one filtered invocation")

    got = render_invocations({"x": ["d_x1", "d_x2"], "z": ["d_z1"]}, entries, entries)
    if got != ["x", "z"]:
        raise AssertionError(f"a partial resume produced {got}")
    out.append("  a partial resume over some constructs -> one invocation each, sorted")

    # The mutation that matters: every construct has work, but the selection was
    # filtered, so the run must NOT claim whole-file scope.
    got = render_invocations(everything, narrowed, entries)
    if got == [None]:
        raise AssertionError("a filtered selection claimed whole-file scope, which is what "
                             "shrank the class index")
    out.append("  work on every construct but a filtered selection -> per construct, not whole")
    return out


def test_design_md5_convention_is_pinned() -> list[str]:
    """The digest table is keyed on the 200 bp design element, folded to upper case.

    Two ways to get this wrong have both already happened in this project, so both
    are pinned here rather than described in a comment.

    Case: the same 200 bp folds to 85c88ae6... and, unfolded, to 80ff3255... . Both
    values were written down as "the" md5 of that sequence. Two digests for one
    molecule reads as two molecules.

    Length: MHB_rank1's design element folds to the key asserted below; its full
    329 bp plasmid insert folds to something in no key at all. Both digests are
    measured from 11_6_MHB_rank1_mNeongreen_tol2.gb. They are hardcoded because the
    GenBank files live on gitignored scratch, so this test must not need them.

    If the table is ever re-keyed on inserts, the first assertion fails and names
    what changed. Fix the table or the callers, not this test.
    """
    out: list[str] = []
    design_md5 = _tracker.design_md5
    table = _tracker.MHB_DESIGN_MD5

    # Measured: leading 200 bp of MHB_rank1's insert, folded.
    rank1_design = "25cb5fbb633c222a5b9b4d2ea7114ae8"
    # Measured: the whole 329 bp insert of the same plasmid, folded.
    rank1_insert = "99377df96092c57a656290ff9c1efa3f"

    if table.get(rank1_design) != "MHB_rank1_joint_48-58":
        raise AssertionError(
            f"the table no longer keys {rank1_design} to MHB_rank1_joint_48-58; it "
            f"holds {table.get(rank1_design)!r}. The keying convention moved."
        )
    if rank1_insert in table:
        raise AssertionError(
            f"{rank1_insert} is the 329 bp INSERT digest and it is now a table key. "
            f"The table mixes design elements and inserts, so a lookup can no longer "
            f"tell a minP-bearing plasmid from one without it."
        )
    out.append("  keyed on the 200 bp design element; the 329 bp insert digest is not a key")

    # The mechanism, on synthetic sequence: appending a minimal promoter must move
    # the digest. If it did not, one design built on two scaffolds would be
    # indistinguishable at insert level as well as at design level.
    design = "ACGT" * (_tracker.DESIGN_ELEMENT_LEN // 4)
    insert = design + "TTGC" * (_tracker.MINP_BETA_GLOBIN_LEN // 4)
    if design_md5(design) == design_md5(insert):
        raise AssertionError(
            "design_md5 gives one digest for a design element and for that element "
            "plus a promoter, so an insert digest cannot separate two scaffolds "
            "carrying one design"
        )
    if design_md5(design.lower()) != design_md5(design.upper()):
        raise AssertionError(
            "design_md5 does not fold case, so one molecule has two digests"
        )
    out.append("  appending a promoter moves the digest; case folding does not")

    # A miss must say why, since the two ways to miss have different fixes.
    miss = _tracker.lookup_by_md5({"constructs": []}, rank1_insert)
    joined = " ".join(miss["warnings"])
    if miss["reference_name"] is not None or miss["slug"] is not None:
        raise AssertionError(f"an insert digest resolved to something: {miss!r}")
    for needle in (str(_tracker.DESIGN_ELEMENT_LEN), "minimal promoter", "fold the case"):
        if needle not in joined:
            raise AssertionError(
                f"a missed lookup does not mention {needle!r}, so the caller cannot "
                f"tell which of the two mistakes they made; it said: {joined!r}"
            )
    out.append("  an insert digest misses, and the miss names both ways to have got here")
    return out


_TESTS = (
    ("the raw-subtree rule takes both branches", test_raw_subtree_selection),
    ("only a Leica series may reach the renderer", test_render_selection_refuses_everything_but_lif),
    ("every resume state, each from a mutated input", test_dataset_state_branches),
    ("the render set is exactly the work", test_skip_set_is_exactly_the_work),
    ("a dry run cannot write", test_dry_run_cannot_write),
    ("every write resolves under the output root", test_write_confinement),
    ("no output root lands inside a read-only input tree", test_raw_tree_output_is_refused),
    ("no deletion call in this source", test_no_deletion_in_this_source),
    ("the curation translation does work", test_curation_translation_does_work),
    ("the never-emitted columns are refusable", test_never_emitted_columns_would_fail),
    ("the index passes its own two scans", test_index_passes_its_own_checks),
    ("the Micro-Manager refusal is loud", test_micromanager_refusal_is_loud),
    ("index pair claims go through the checker", test_index_pair_claims_go_through_the_checker),
    ("the calibration example keeps [F] and [I] apart", test_calibration_example_keeps_the_two_apart),
    ("the plan admits what it cannot know", test_plan_admits_what_it_cannot_know),
    ("an unfiltered run is one renderer invocation", test_render_invocations),
    ("the design-element md5 convention is pinned", test_design_md5_convention_is_pinned),
)


def run_selftests() -> int:
    failures = 0
    for number, (title, test) in enumerate(_TESTS, start=1):
        print(f"SELF TEST {number}: {title}")
        try:
            for line in test():
                print(line)
        except AssertionError as error:
            failures += 1
            print(f"  FAILED: {error}")
    print()
    if failures:
        print(f"{failures} of {len(_TESTS)} SELF TESTS FAILED")
        return 1
    print(f"ALL {len(_TESTS)} SELF TESTS PASSED")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=("Drive the wet-lab validation stages from a raw root to an organised "
                     "post-processed tree."),
        epilog=("The Micro-Manager data is out of scope and the reason is printed on every run. "
                "Run --selftest first, then --dry-run: the plan is printed by a code path that "
                "cannot write."),
    )
    parser.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT,
                        help="raw root, read-only. Its raw/ and raw_lif/ subtrees are walked.")
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT,
                        help="output root. Nothing outside it is ever written.")
    parser.add_argument("--curation", type=Path, default=None,
                        help="curated manifest. Defaults to <raw root>/curation.csv.")
    parser.add_argument("--tracker", type=Path, default=None,
                        help="tracker workbook. Defaults to <raw root>/tracker/"
                             "Experiments_tracker.xlsx.")
    parser.add_argument("--construct", default=None,
                        help="render only this construct slug. The class partition always runs "
                             "over every series in the file.")
    parser.add_argument("--only-chosen", action="store_true",
                        help="render only the constructs the curated manifest marks chosen, for "
                             "the date the source carries.")
    parser.add_argument("--force", action="store_true",
                        help="re-render every selected dataset whatever its state. Overwrites in "
                             "place; removes nothing.")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the full plan and write nothing")
    parser.add_argument("--selftest", action="store_true",
                        help="run every check, including the mutation tests, and exit")
    return parser.parse_args(argv)


def _driver_command(args: argparse.Namespace) -> str:
    parts = [f"    --raw-root {args.raw_root}", f"    --out-root {args.out_root}"]
    if args.curation:
        parts.append(f"    --curation {args.curation}")
    if args.construct:
        parts.append(f"    --construct {args.construct}")
    if args.only_chosen:
        parts.append("    --only-chosen")
    return ("module load anaconda\n"
            "export PYTHONPATH=/hpc/scratch/group.data.science/yang-joon.kim/"
            "agenticCRE-validation-pylibs:$PYTHONPATH\n"
            f"conda run -n viscy python {Path(__file__).name} \\\n"
            + " \\\n".join(parts))


def main(argv: list[str] | None = None) -> int:  # noqa: C901 - one block per stage
    args = parse_args(argv)
    if args.selftest:
        return run_selftests()

    started = time.time()
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    raw_root = args.raw_root.resolve()
    out_root = args.out_root.resolve()
    curation_path = (args.curation or (raw_root / "curation.csv")).resolve()
    tracker_path = (args.tracker
                    or (raw_root / "tracker" / "Experiments_tracker.xlsx")).resolve()

    if not raw_root.is_dir():
        print(f"no such raw root: {raw_root}")
        return 2
    refusal = refuse_raw_tree_output(out_root, raw_root)
    if refusal is not None:
        print(refusal)
        return 2
    if raw_root == out_root:
        print(f"refusing to run: the raw root and the output root are the same path {raw_root}")
        return 2

    print("=" * 78)
    print("STAGE A  the curated manifest, verified and never regenerated")
    print("=" * 78)
    curation = require_curation(curation_path)
    if not curation["present"]:
        print(f"  the curated manifest is absent: {curation_path}")
        print("  This driver does not regenerate it. 00_curate.py writes it beside the raw tree,")
        print("  outside this driver's output root, and every write this driver performs resolves")
        print("  under that root. Without the manifest every construct slug would resolve off a")
        print("  series-name token instead of the tracker, so the run stops here. Make it with:")
        print()
        for line in curation["command"].splitlines():
            print(f"    {line}")
        return 2
    print(f"  {curation['path']}")
    print(f"  {curation['n_rows']} row(s), {curation['bytes']} bytes, modified "
          f"{curation['modified_utc']} [M]")
    print(f"  columns never emitted from it: {list(NEVER_EMITTED_CURATION_COLUMNS)}")
    print()

    print("=" * 78)
    print("STAGE B  discover")
    print("=" * 78)
    discovery = discover(raw_root)
    print(f"  {discovery['rule']}")
    for kind, count in sorted(discovery["counts"].items()):
        print(f"  {kind:<12} {count}")
    if not discovery["lif_files"]:
        print(f"  no Leica .lif under {raw_root}. This driver renders that data only.")
        return 2
    print(f"  {len(discovery['lif_files'])} .lif file(s): "
          f"{[p.name for p in discovery['lif_files']]}")
    print()
    print("  THE MICRO-MANAGER DATA IS OUT OF SCOPE FOR THIS DRIVER.")
    if discovery["micromanager"]:
        print(f"  {len(discovery['micromanager'])} record(s) discovered and not rendered:")
        for record in discovery["micromanager"]:
            print(f"    {record['dataset_id_provisional']} "
                  f"({record.get('position') or 'no position'})  "
                  f"{Path(str(record['path'])).name}")
        for title, detail, tag in MM_OUT_OF_SCOPE:
            print(f"    - {title} {tag}")
            print(f"      {detail}")
        print(f"    {MM_RENDERER}")
    else:
        print("  none discovered under the subtrees walked, so the refusal applied to nothing.")
    print(f"  {len(discovery['exported'])} exported RGB TIFF(s) excluded: {EDITED_OUT_OF_SCOPE}")
    if discovery["other"]:
        print(f"  {len(discovery['other'])} record(s) of an unrecognised kind, not rendered:")
        for record in discovery["other"]:
            print(f"    {record.get('source_kind')}  {Path(str(record['path'])).name}")
    print()

    exit_code = 0
    for lif_path in discovery["lif_files"]:
        print("=" * 78)
        print(f"STAGE C  plan {lif_path.name}")
        print("=" * 78)
        plan = build_plan(lif_path, curation_path, tracker_path)
        print(f"  {len(plan['entries'])} series, {len(plan['classes'])} acquisition class(es)")
        print(f"  construct table: {plan['resolution_route']}")
        for line in plan["coverage"]:
            print(line)

        summary = curation_summary(curation["rows"], plan["date"])
        selected = plan["entries"]
        if args.construct:
            selected = [e for e in selected if e["construct_slug"] == args.construct]
            if not selected:
                available = sorted({e["construct_slug"] for e in plan["entries"]})
                print(f"  no series matched --construct {args.construct!r}. Available: "
                      f"{available}")
                return 2
        if args.only_chosen:
            keep = chosen_slugs(summary)
            held = sorted({e["construct_slug"] for e in selected} - keep)
            selected = [e for e in selected if e["construct_slug"] in keep]
            print(f"  --only-chosen kept {sorted(keep & {e['construct_slug'] for e in selected})}"
                  f", held back {held}")
            if not selected:
                print("  the manifest marks none of this file's constructs chosen. Nothing to do.")
                return 2

        states = plan_states(plan["entries"], out_root)
        needing = constructs_needing_work(selected, states, args.force)
        selected_ids = {e["dataset_id"] for e in selected}
        skipping = sorted(d for d in selected_ids
                          if states[d]["state"] == STATE_COMPLETE and not args.force)
        print()
        for line in format_plan(plan, states, selected, needing, out_root, args.force):
            print(line)

        if args.dry_run:
            print("=" * 78)
            print("DRY RUN  nothing was written")
            print("=" * 78)
            print(f"  {sum(len(v) for v in needing.values())} dataset(s) would be rendered across "
                  f"{len(needing)} construct(s): {sorted(needing)}")
            print(f"  {len(skipping)} of the {len(selected_ids)} selected dataset(s) would be "
                  f"skipped as {STATE_COMPLETE}")
            print(f"  {out_root / INDEX_NAME} would be rebuilt from every series in the file")
            print("  Every write in this driver goes through one function that raises during a")
            print("  dry run, so this path had no way to leave a file behind.")
            print()
            continue

        print("=" * 78)
        print("STAGE D  render")
        print("=" * 78)
        if not needing:
            print(f"  nothing to render. All {len(selected_ids)} selected dataset(s) are "
                  f"{STATE_COMPLETE}:")
            for dataset in skipping:
                print(f"    SKIP {dataset}: {states[dataset]['reason']}")
            print("  Re-render any of them with --force. Nothing was removed.")
        else:
            for dataset in sorted(states):
                state = states[dataset]
                if dataset in selected_ids and state["state"] == STATE_COMPLETE and not args.force:
                    print(f"  SKIP {dataset}: {state['reason']}")
                elif dataset in selected_ids and state["state"] == STATE_SUPERSEDED:
                    print(f"  RE-RENDER {dataset}: {state['state']} -- {state['reason']}")
            print()
            invocations = render_invocations(needing, selected, plan["entries"])
            for slug in invocations:
                to_render = [r for r in plan["records"]
                             if slug is None or r["construct_slug"] == slug]
                assert_render_selection(to_render)
                label = ("the whole file" if slug is None
                         else f"construct {slug} ({len(needing[slug])} dataset(s) needing work)")
                print(f"  --- renderer, {label} ---")
                inner = argparse.Namespace(curation=curation_path, construct=slug)
                code = render_batch(lif_path, out_root, curation_path, tracker_path, slug, inner)
                if code != 0:
                    print(f"  the renderer returned {code} for {label}")
                    exit_code = code
            all_constructs = {e["construct_slug"] for e in plan["entries"]}
            if invocations != [None]:
                print(f"  NOTE  the renderer ran on {sorted(needing)} and not on the whole file, "
                      "so COMPARABILITY.csv and COMPARABILITY.md now hold that scope alone and "
                      f"no longer cover {sorted(all_constructs - set(needing))}. Both are the "
                      "renderer's files and it scopes them to its own invocation. INDEX.md below "
                      "is rebuilt from every series in the file and is the cumulative record; a "
                      "run with no --construct filter restores the other two.")
        print()

        print("=" * 78)
        print(f"STAGE E  {INDEX_NAME}")
        print("=" * 78)
        states = plan_states(plan["entries"], out_root)
        rows = index_rows(plan, states, out_root)
        for line in assert_index_pairs_are_legal(rows):
            print(line)
        text = build_index(plan, rows, discovery, curation, summary, states, out_root,
                           _driver_command(args), timestamp, args.only_chosen)
        for line in assert_every_value_line_tagged(text.splitlines()):
            print(line)
        for line in check_vocabulary({INDEX_NAME: text}):
            print(line)
        index_path = _write_text(out_root / INDEX_NAME, text, out_root, dry_run=False)
        print(f"  {index_path}  {len(rows)} dataset row(s)")

        counts = Counter(state["state"] for state in states.values())
        print(f"  states now: {dict(counts)}")
        for dataset in sorted(states):
            state = states[dataset]
            if state["state"] != STATE_COMPLETE:
                print(f"    {state['state']} {dataset}: {state['reason']}")

        stray = sorted(p for p in out_root.glob("*")
                       if p.is_dir() and p.name not in {r["dataset_id"] for r in rows})
        if stray:
            print(f"  {len(stray)} directory(ies) under the output root with no row in this "
                  "index. Named, never removed -- this filesystem has no snapshots and no trash:")
            for path in stray:
                print(f"    STRAY {path}")
        print()

    print(f"deleted 0 files. Nothing outside {out_root} was written.")
    print(f"elapsed {time.time() - started:.1f} s")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
