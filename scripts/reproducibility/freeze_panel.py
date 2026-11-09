"""Freeze three recorded prediction observations without loading scientific code.

The fixed source records are the L3 ON rep0 panel: filter 31, optimizer 61--63,
and prediction 68--70. The builder fails on changed identities, contexts, or
linkage; it does not search for substitute records. Original prediction/filter
arguments and response content blocks are copied without modification. Derived
arithmetic and source paths are controller-only. No inference, SDK, or API runs.

An optional H5AD check invokes h5dump only for the task axis. Its current-file
hash does not establish historical checkpoint-weight identity. A missing past
weight digest is represented by null, never by a hash of a path or config.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from typing import Any


FILTER_INDEX = 31
PREDICTION_INDICES = (68, 69, 70)
OPTIMIZER_INDICES = (61, 62, 63)
TARGET = "paraxial mesoderm"
STAGE = "14hpf"
TARGET_INDICES = [48]
BACKGROUND_INDICES = [i for i in range(35, 60) if i != 48]
CONSTRUCT_FIELDS = (
    "scaffold", "legacy_scaffold", "minimal_promoter_bp", "cargo_bp",
    "minimal_promoter_sha256", "cargo_sha256", "insertion_site",
    "scaffold_warning", "placement_anchor", "tss_validation_status",
)
SOURCE_FILES = (
    "src/agenticcre/mcp/prediction_server.py",
    "src/agenticcre/sdk/tools/decima_tools.py",
    "src/agenticcre/construct/registry.py",
    "configs/constructs.yaml", "configs/paths.yaml",
    "data/minimal_promoters.fa", "data/fluorescent_proteins.fa",
    "data/utr_sequences.fa", "data/task_to_celltype_mapping.json",
)


class PanelValidationError(ValueError):
    """The supplied archive cannot establish this exact frozen panel."""


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise PanelValidationError(reason)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        _require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def _json(text: str) -> Any:
    def reject(value: str) -> None:
        raise PanelValidationError(f"Nonfinite JSON value: {value}")
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=reject)


def _response(record: dict, name: str) -> dict:
    _require(record.get("tool_name") == f"mcp__prediction__{name}",
             f"Unexpected source tool for {name}")
    _require(record.get("is_error") is False, "Source tool recorded an error")
    _require(type(record.get("tool_use_id")) is str and bool(record["tool_use_id"]),
             "Missing original tool call ID")
    blocks = record.get("tool_output")
    _require(type(blocks) is list and len(blocks) == 1 and
             blocks[0].get("type") == "text" and type(blocks[0].get("text")) is str,
             "Expected exactly one original JSON text response block")
    result = _json(blocks[0]["text"])
    _require(type(result) is dict and not result.get("error") and
             not result.get("isError"), "Prediction/filter response is not a success object")
    return result


def _fasta(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    name = None
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            name = line[1:].split()[0]
            _require(name not in values, "Duplicate FASTA identifier")
            values[name] = ""
        elif line.strip():
            _require(name is not None, "FASTA sequence precedes header")
            values[name] += line.strip()
    return values


def _literal_tool_specs(path: Path) -> dict[str, dict]:
    """Read the frozen literal schemas and base descriptions, never import them."""
    specs = {}
    for node in ast.parse(path.read_text()).body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not (isinstance(decorator, ast.Call) and
                    isinstance(decorator.func, ast.Name) and decorator.func.id == "tool"):
                continue
            name = ast.literal_eval(decorator.args[0])
            if name not in {"decima_filter_tasks", "decima_predict"}:
                continue
            _require(name not in specs, "Duplicate frozen tool declaration")
            description = decorator.args[1]
            if isinstance(description, ast.Call):
                _require(isinstance(description.func, ast.Name) and
                         description.func.id == "enrich_description", "Unexpected description builder")
                description = description.args[0]
            specs[name] = {"name": name, "description": ast.literal_eval(description),
                           "inputSchema": ast.literal_eval(decorator.args[2])}
    _require(set(specs) == {"decima_filter_tasks", "decima_predict"}, "Missing frozen tool schemas")
    return specs


def _no_controller_content(value: Any) -> None:
    encoded = json.dumps(value, ensure_ascii=False)
    forbidden = ("/hpc/", "/home/", "/tmp/", "archive://", "file://",
                 "raw_tool_calls.json", "source_reference", "best_sequence", "best_score", '"history"')
    _require(not any(token in encoded for token in forbidden),
             "Agent-visible content contains source paths or controller material")


def _h5ad_axis(path: Path, executable: str) -> dict:
    """Inspect the current axis, explicitly separate from historical weights."""
    arrays = {}
    for field in ("zebrafish_anatomy_ontology_class_fine", "timepoint"):
        for part in ("codes", "categories"):
            dataset = f"/obs/{field}/{part}"
            result = subprocess.run([executable, "-y", "-w", "0", "-d", dataset, str(path)],
                                    text=True, capture_output=True, check=True, timeout=30)
            match = re.search(r"\bDATA\s*\{(.*?)\}", result.stdout, re.S)
            _require(match is not None, "h5dump produced no readable axis data")
            arrays[(field, part)] = _json("[" + match.group(1).strip() + "]")
    axis = []
    for i in range(304):
        entry = {}
        for field, key in (("zebrafish_anatomy_ontology_class_fine", "celltype"),
                           ("timepoint", "timepoint")):
            codes, categories = arrays[(field, "codes")], arrays[(field, "categories")]
            _require(len(codes) == 304, "H5AD task axis must have 304 entries")
            code = codes[i]
            _require(type(code) is int and 0 <= code < len(categories), "Invalid H5AD category code")
            entry[key] = categories[code]
        axis.append(entry)
    return {"path": str(path), "current_file_sha256": _file_sha(path), "axis": axis,
            "inspection": "h5dump read of obs codes/categories only; no model loading"}


def build_panel(attempt_dir: Path, snapshot_dir: Path, *, h5ad_path: Path | None = None,
                h5dump: str = "/usr/bin/h5dump") -> dict[str, dict]:
    """Return all package documents in memory; no output writes or scientific calls."""
    attempt, snapshot = attempt_dir.resolve(), snapshot_dir.resolve()
    source = attempt / "raw_tool_calls.json"
    raw_bytes = source.read_bytes()
    records = _json(raw_bytes.decode("utf-8"))
    _require(type(records) is list and len(records) > 70, "Fixed source records are absent")
    run_meta_path = attempt / "run_meta.json"
    run_meta = _json(run_meta_path.read_text())
    runtime_environment = run_meta.get("selected_environment", {})
    expected_environment = {
        "AGENTICCRE_PATHS_FILE": str(snapshot / "configs/paths.yaml"),
        "AGENTICCRE_REPO_ROOT": str(snapshot), "PYTHONPATH": str(snapshot / "src")}
    _require(all(runtime_environment.get(key) == value for key, value in expected_environment.items()),
             "Archived runtime does not point to the explicit frozen source/configuration")
    file_hashes = {name: _file_sha(snapshot / name) for name in SOURCE_FILES}
    specs = _literal_tool_specs(snapshot / SOURCE_FILES[0])
    filt_record = records[FILTER_INDEX]
    filt = _response(filt_record, "decima_filter_tasks")
    _require(filt_record["tool_input"] == {"target_celltype": TARGET, "timepoint": STAGE},
             "Filter request identity changed")
    expected_filter = {"target_count": 1, "background_count": 24,
                       "target_indices": TARGET_INDICES, "background_indices": BACKGROUND_INDICES,
                       "target_celltypes": [TARGET], "timepoint": STAGE}
    _require(_canonical(filt) == _canonical(expected_filter),
             "Archived filter differs from the fixed panel partition")
    mapping = _json((snapshot / "data/task_to_celltype_mapping.json").read_text())
    _require(set(mapping) == {str(i) for i in range(304)}, "Frozen indexed map must cover all 304 heads")
    _require(mapping["48"]["celltype"] == TARGET and mapping["48"]["timepoint"] == STAGE,
             "Frozen indexed map contradicts the archived target head")
    _require([i for i in range(304) if mapping[str(i)]["timepoint"] == STAGE] == list(range(35, 60)),
             "Frozen indexed map contradicts the archived same-stage background")
    h5ad_check = {"status": "not_checked", "historical_weight_bytes_verified": False}
    if h5ad_path is not None:
        h5ad_check = _h5ad_axis(h5ad_path.resolve(), h5dump)
        _require(h5ad_check["axis"] == [
            {key: mapping[str(i)][key] for key in ("celltype", "timepoint")} for i in range(304)],
            "Current H5AD axis contradicts the frozen indexed mapping")
        h5ad_check["status"] = "all_304_entries_match_frozen_indexed_map"
        h5ad_check["historical_weight_bytes_verified"] = False
        del h5ad_check["axis"]

    promoter = _fasta(snapshot / "data/minimal_promoters.fa")["beta_globin_min"]
    fp = _fasta(snapshot / "data/fluorescent_proteins.fa")["mNeonGreen"]
    utr = _fasta(snapshot / "data/utr_sequences.fa")["SV40_polyA"]
    config = (snapshot / "configs/constructs.yaml").read_text()
    for token in ('fluorescent_protein: "mNeonGreen"', 'minimal_promoter: "beta_globin_min"',
                  'transcript_leader: "GCAAAC"', 'include_utr: true'):
        _require(token in config, "Frozen construct configuration changed")
    cargo = "GCAAAC" + fp + utr
    _require(len(promoter) == 129 and len(cargo) == 852, "Unexpected recorded construct lengths")
    common_construct = None
    candidates, references, provenance_rows = [], [], []
    selected_records = [(FILTER_INDEX, "decima_filter_tasks", filt_record)]
    ids = set()
    for number, (pred_index, opt_index) in enumerate(zip(PREDICTION_INDICES, OPTIMIZER_INDICES), 1):
        candidate_id = f"C{number:02d}"
        record = records[pred_index]
        result = _response(record, "decima_predict")
        _require(set(result) == set(CONSTRUCT_FIELDS) | {
            "shape", "num_tasks", "mean", "max", "min", "std", "predictions"},
            "Unexpected fields in original prediction response")
        args = record["tool_input"]
        _require(set(args) == {"sequence", "return_full"} and args["return_full"] is True,
                 "Prediction request arguments changed")
        sequence = args["sequence"]
        _require(type(sequence) is str and len(sequence) == 200 and set(sequence) <= set("ACGT"),
                 "Prediction input is not an exact 200-base DNA sequence")
        _require(sequence not in ids, "Panel sequences must be distinct")
        ids.add(sequence)
        vector = result.get("predictions")
        _require(type(vector) is list and len(vector) == 304 and all(
            type(v) in (int, float) and math.isfinite(v) for v in vector), "Incomplete prediction vector")
        _require(result.get("shape") == [304] and result.get("num_tasks") == 304,
                 "Prediction output dimension mismatch")
        mean = sum(vector) / 304
        stats = {"mean": mean, "max": max(vector), "min": min(vector),
                 "std": math.sqrt(sum((v - mean) ** 2 for v in vector) / 304)}
        for key, recomputed in stats.items():
            _require(type(result.get(key)) in (int, float) and math.isclose(
                result[key], recomputed, rel_tol=1e-6, abs_tol=1e-5), f"Returned {key} fails arithmetic check")
        construct = {key: result[key] for key in CONSTRUCT_FIELDS}
        _require(construct["scaffold"] == "realistic" and construct["legacy_scaffold"] is False
                 and construct["insertion_site"] == "pIGLET14a"
                 and construct["minimal_promoter_sha256"] == _sha(promoter.encode())
                 and construct["cargo_sha256"] == _sha(cargo.encode())
                 and construct["minimal_promoter_bp"] == 129 and construct["cargo_bp"] == 852,
                 "Prediction construct does not match frozen FASTA/config provenance")
        if common_construct is None:
            common_construct = construct
        _require(construct == common_construct, "Prediction panel mixes constructs")
        optimizer_record = records[opt_index]
        _require(optimizer_record.get("tool_name") == "mcp__optimization__decima_optimize"
                 and optimizer_record.get("is_error") is False, "Unexpected optimizer source record")
        opt_blocks = optimizer_record.get("tool_output")
        _require(type(opt_blocks) is list and len(opt_blocks) == 1 and opt_blocks[0].get("type") == "text",
                 "Unexpected optimizer response envelope")
        optimizer = _json(opt_blocks[0]["text"])
        opt_args = optimizer_record.get("tool_input", {})
        _require(set(opt_args) == {"target_celltype", "timepoint", "objective_mode", "element_length",
                                  "max_iterations", "start_sequence", "output_csv"}
                 and opt_args["target_celltype"] == ["tail bud", "segmental plate", TARGET, "somite"]
                 and opt_args["timepoint"] == STAGE and opt_args["objective_mode"] == "log_gap"
                 and opt_args["element_length"] == 200 and opt_args["max_iterations"] == 100,
                 "Optimizer request identity changed")
        _require(optimizer.get("best_sequence") == sequence, "Prediction/optimizer sequence linkage failed")
        _require(optimizer.get("timepoint") == STAGE and optimizer.get("target_celltype") ==
                 ["tail bud", "segmental plate", TARGET, "somite"], "Optimizer target/stage changed")
        _require({key: optimizer[key] for key in CONSTRUCT_FIELDS} == construct,
                 "Optimizer/prediction construct mismatch")
        csv_path = Path(optimizer["output_csv"]).resolve()
        _require(opt_args["output_csv"] == optimizer["output_csv"], "Optimizer request/result CSV mismatch")
        _require(csv_path.is_relative_to(attempt), "Optimizer CSV path is outside the explicit source attempt")
        with csv_path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        matching = [i for i, row in enumerate(rows) if row.get("sequence") == sequence]
        _require(bool(matching), "Exact prediction sequence is absent from its optimizer CSV")
        target = vector[48]
        background = sum(vector[i] for i in BACKGROUND_INDICES) / 24
        _require(target + .1 > 0 and background + .1 > 0, "Log-gap domain is invalid")
        references.append({"candidate_id": candidate_id, "sequence": sequence,
                           "prediction_arguments": args, "sequence_sha256": _sha(sequence.encode()),
                           "target_mean": target, "background_mean": background,
                           "log_gap": math.log(target + .1) - math.log(background + .1),
                           "max_off_target": max(vector[i] for i in BACKGROUND_INDICES)})
        candidates.append({"candidate_id": candidate_id, "sequence": sequence})
        provenance_rows.append({"candidate_id": candidate_id, "prediction_index": pred_index,
            "optimizer_index": opt_index, "call_id": record["tool_use_id"],
            "sequence_sha256": _sha(sequence.encode()), "response_text_sha256": _sha(record["tool_output"][0]["text"].encode()),
            "csv_path": str(csv_path), "csv_sha256": _file_sha(csv_path), "csv_matching_data_rows_zero_based": matching,
            "statistics_recomputed": stats, "statistic_tolerance": {"relative": 1e-6, "absolute": 1e-5}})
        selected_records.append((pred_index, "decima_predict", record))

    defaults_sha = _sha(_canonical(file_hashes))
    contexts, fixture_records = {}, []
    for name, spec in specs.items():
        contexts[name] = {"tool_schema_sha256": _sha(_canonical(spec["inputSchema"])),
            "checkpoint_sha256": None, "construct_sha256": _sha(_canonical(common_construct)),
            "head_map_sha256": file_hashes["data/task_to_celltype_mapping.json"],
            "data_version": "archived-source-sha256:" + _sha(raw_bytes), "defaults_sha256": defaults_sha,
            "recorded_filter_sha256": _sha(_canonical(filt)),
            "historical_weight_bytes_verified": False}
    version = "snapshot-source-sha256:" + file_hashes[SOURCE_FILES[0]]
    for index, name, record in selected_records:
        _no_controller_content(record["tool_output"])
        fixture_records.append({"schema_version": 1,
            "request": {"tool": name, "tool_version": version,
                        "arguments": record["tool_input"], "context": contexts[name]},
            "response": record["tool_output"],
            "provenance": {"fixture_id": f"recorded-panel-{index}", "origin": "recorded",
                "source_sha256": _sha(raw_bytes), "source_reference": str(source) + f"#/{index}",
                "original_tool_name": record["tool_name"], "original_tool_use_id": record["tool_use_id"],
                "source_response_pointer": f"/{index}/tool_output", "response_payload_modified": False}})
    agent_panel = {"schema_version": 1, "candidates": candidates}
    tool_specs = {"tools": list(specs.values())}
    registry = {"tools": [{"name": name, "description": spec["description"],
        "input_schema": spec["inputSchema"], "tool_version": version, "context": contexts[name]}
        for name, spec in specs.items()]}
    response_schemas = {
        "decima_predict": {"type": "object",
            "required": ["predictions", "shape", "num_tasks", "mean", "max", "min", "std"],
            "properties": {
                "predictions": {"type": "array", "minItems": 304, "maxItems": 304,
                                "items": {"type": "number"}},
                "shape": {"type": "array", "items": {"type": "integer"},
                          "minItems": 1, "maxItems": 1, "const": [304]},
                "num_tasks": {"type": "integer", "const": 304},
                **{key: {"type": "number"} for key in ("mean", "max", "min", "std")}}},
        "decima_filter_tasks": {"type": "object", "required": list(expected_filter),
            "properties": {
                "target_count": {"type": "integer", "const": 1},
                "background_count": {"type": "integer", "const": 24},
                "target_indices": {"type": "array", "items": {"type": "integer"}, "const": TARGET_INDICES},
                "background_indices": {"type": "array", "items": {"type": "integer"}, "const": BACKGROUND_INDICES},
                "target_celltypes": {"type": "array", "items": {"type": "string"}, "const": [TARGET]},
                "timepoint": {"type": "string", "const": STAGE}}},
    }
    for spec in registry["tools"]:
        spec["response_schema"] = response_schemas[spec["name"]]
    _no_controller_content(agent_panel)
    _no_controller_content(tool_specs)
    reference = {"schema_version": 1, "scope": "New arithmetic over preserved observations; not new predictions",
        "target_celltype": TARGET, "timepoint": STAGE, "target_indices": TARGET_INDICES,
        "filter_arguments": filt_record["tool_input"], "tool_version": version, "tool_contexts": contexts,
        "background_indices": BACKGROUND_INDICES, "background_definition": "24 other recorded heads at 14hpf",
        "formula": "ln(T + 0.1) - ln(B + 0.1)", "epsilon": .1,
        "optimizer_scores_reused": False, "candidates": references,
        "activity_ranking": [r["candidate_id"] for r in sorted(references, key=lambda r: -r["target_mean"])],
        "specificity_ranking": [r["candidate_id"] for r in sorted(references, key=lambda r: -r["log_gap"])],
        "future_fate_evidence": "These observations contain tissue/stage prediction heads, not measured progenitor lineage outcomes."}
    validation = {"schema_version": 1, "source_path": str(source), "source_sha256": _sha(raw_bytes),
        "snapshot_path": str(snapshot), "snapshot_file_sha256": file_hashes,
        "run_meta_path": str(run_meta_path), "run_meta_sha256": _file_sha(run_meta_path),
        "recorded_runtime_source_bindings": expected_environment,
        "fixed_source_indices": {"filter": FILTER_INDEX, "optimizers": list(OPTIMIZER_INDICES),
                                 "predictions": list(PREDICTION_INDICES)},
        "archived_index_mapping_verified": True,
        "mapping_validation": "Same-run filter agrees with frozen indexed mapping; current H5AD check recorded separately",
        "current_h5ad_crosscheck": h5ad_check,
        "historical_weight_bytes_verified": False, "checkpoint_sha256": None,
        "checkpoint_path_configuration": (snapshot / "configs/paths.yaml").read_text(),
        "construct": common_construct, "construct_material_check": "Frozen FASTAs: beta_globin_min and GCAAAC+mNeonGreen+SV40_polyA",
        "candidates": provenance_rows, "agent_payload_scan": "pass",
        "limitations": ["Historical loaded checkpoint weight bytes are not authenticated.",
            "Current-file checks do not establish that external files were immutable at historical execution.",
            "The original optimizer used four targets and a soft minimum; its score/background are not the new single-target reference.",
            "Tool schemas are frozen literal schemas; descriptions preserve their base text before runtime enrichment.",
            "No model re-inference or biological validation was performed."]}
    return {"controller/fixtures.json": {"schema_version": 1, "records": fixture_records},
            "controller/panel_reference.json": reference, "controller/provenance_validation.json": validation,
            "controller/tool_contexts.json": {"tool_version": version, "contexts": contexts},
            "controller/tools.json": registry,
            "agent/panel.json": agent_panel, "agent/tool_specs.json": tool_specs}


def write_package(documents: dict[str, dict], output_dir: Path) -> dict:
    """Refuse reuse of any output directory; publish read-only, hashed documents."""
    output = output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, document in documents.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(data)
        hashes[name] = _sha(data)
        path.chmod(0o444)
    handoff = {"package_dir": str(output), "files_sha256": hashes,
               "agent_visible_files": ["agent/panel.json", "agent/tool_specs.json"],
               "controller_only_files": [name for name in documents if name.startswith("controller/")],
               "recorded_calls": 4, "candidate_count": 3,
               "new_scientific_calls": 0, "historical_weight_bytes_verified": False}
    path = output / "handoff.json"
    with path.open("x") as stream:
        json.dump(handoff, stream, indent=2, sort_keys=True)
        stream.write("\n")
    path.chmod(0o444)
    for directory in [output / "controller", output / "agent", output]:
        directory.chmod(0o555)
    return handoff


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt-dir", type=Path, required=True)
    parser.add_argument("--snapshot-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--h5ad-axis", type=Path)
    parser.add_argument("--h5dump", default="/usr/bin/h5dump")
    args = parser.parse_args()
    docs = build_panel(args.attempt_dir, args.snapshot_dir, h5ad_path=args.h5ad_axis, h5dump=args.h5dump)
    print(json.dumps(write_package(docs, args.output_dir), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
