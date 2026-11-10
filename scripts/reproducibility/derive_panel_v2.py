"""Prepare a closed v2 replay envelope from the immutable v1 recorded panel.

This module reads frozen source as AST/text; it never imports or executes it.
The recorded full-vector payloads are preserved exactly. Summary responses are
explicit deterministic projections removing ONLY ``predictions``. Omitted and
false return_full stay summary-only. The only default-equivalent extension is
explicit legacy_scaffold=false. No sequence, cell-type, stage, or cargo aliases
are inferred. All 19 requests accepted by the finite v2 schemas have fixtures.

The unchanged v1 loader permits recorded/synthetic origin labels. Consequently
derived fixtures use origin=synthetic plus mandatory, explicit derivation
provenance; they are never represented as original observations. The package
manifest separately counts original recorded payloads and derived fixtures.
"""

from __future__ import annotations

import argparse
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any


PANEL_VERSION = "bounded-panel-derived-v2"
SDK_SOURCE = "src/agenticcre/sdk/tools/decima_tools.py"
MCP_SOURCE = "src/agenticcre/mcp/prediction_server.py"
ROUTING_SOURCES = ("src/agenticcre/mcp/slurm_wrapper.py", "src/agenticcre/sdk/execution.py")
REQUIRED_V1 = (
    "controller/fixtures.json", "controller/panel_reference.json",
    "controller/provenance_validation.json", "controller/tools.json",
    "controller/tool_contexts.json", "agent/panel.json", "agent/tool_specs.json",
)


class DerivationError(ValueError):
    """The supplied panel/source does not establish the declared derivation."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise DerivationError(message)


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_value(data: str | bytes) -> Any:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(value):
        raise DerivationError(f"Nonfinite JSON value: {value}")
    return json.loads(data, object_pairs_hook=unique, parse_constant=nonfinite)


def _function(tree, name):
    matches = [node for node in ast.walk(tree)
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name]
    require(len(matches) == 1, f"Expected one frozen {name} function")
    return matches[0]


def _same_ast(left, right):
    return ast.dump(left, include_attributes=False) == ast.dump(right, include_attributes=False)


def verify_source(snapshot: Path, original_validation: dict) -> dict:
    """Check the isolated projection/default semantics without executing source."""
    require(str(snapshot.resolve()) == original_validation["snapshot_path"],
            "Explicit snapshot differs from v1 provenance")
    components = {}
    for relative in (SDK_SOURCE, MCP_SOURCE, *ROUTING_SOURCES):
        path = snapshot / relative
        raw = path.read_bytes()
        digest = sha(raw)
        if relative in original_validation["snapshot_file_sha256"]:
            require(digest == original_validation["snapshot_file_sha256"][relative],
                    "Frozen source hash differs from v1 provenance")
        components[relative] = {"path": str(path), "sha256": digest}
    sdk = ast.parse((snapshot / SDK_SOURCE).read_text())
    function = _function(sdk, "decima_predict")
    names = [arg.arg for arg in function.args.args]
    defaults = dict(zip(names[len(names) - len(function.args.defaults):], function.args.defaults))
    for name in ("return_full", "legacy_scaffold"):
        require(name in defaults and isinstance(defaults[name], ast.Constant)
                and defaults[name].value is False, f"Frozen {name} default must be literal false")
    require(isinstance(defaults.get("target_celltype"), ast.Constant)
            and defaults["target_celltype"].value is None, "Unexpected target default")
    loads = [node for node in ast.walk(function)
             if isinstance(node, ast.Name) and node.id == "return_full"]
    require(len(loads) == 1 and isinstance(loads[0].ctx, ast.Load),
            "return_full affects more than the isolated output projection")
    expected = ast.parse('if return_full:\n    result["predictions"] = predictions.tolist()\nreturn result').body
    require(len(function.body) >= 2 and all(_same_ast(a, b) for a, b in zip(function.body[-2:], expected)),
            "Frozen output projection must add only predictions immediately before returning result")
    require(not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in {"locals", "globals", "eval", "exec"} for node in ast.walk(function)),
            "Default-equivalence proof does not support introspective execution")
    mcp = _function(ast.parse((snapshot / MCP_SOURCE).read_text()), "decima_predict_mcp")
    calls = [node for node in ast.walk(mcp) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "execute_with_slurm"]
    expected_call = ast.parse(
        'execute_with_slurm("decima_predict", args, '
        'direct_handler=lambda name, payload: mod.decima_predict(**payload))', mode="eval").body
    require(len(calls) == 1 and _same_ast(calls[0], expected_call),
            "Frozen MCP predictor no longer forwards the argument dictionary unchanged")
    run_meta = Path(original_validation["run_meta_path"])
    metadata_bytes = run_meta.read_bytes()
    require(sha(metadata_bytes) == original_validation["run_meta_sha256"], "Archived runtime metadata changed")
    require(json_value(metadata_bytes)["selected_environment"].get("AGENTICCRE_EXECUTION_MODE") == "direct",
            "Projection verification is scoped to the recorded direct execution path")
    wrapper = _function(ast.parse((snapshot / ROUTING_SOURCES[0]).read_text()), "execute_with_slurm")
    forwarding = ast.parse(
        "return await asyncio.to_thread(router.execute, tool_name, tool_input, direct_handler=direct_handler)").body[0]
    require(_same_ast(wrapper.body[-1], forwarding), "Frozen wrapper forwarding changed")
    router = _function(ast.parse((snapshot / ROUTING_SOURCES[1]).read_text()), "execute")
    direct_return = ast.parse("return direct_handler(tool_name, tool_input)").body[0]
    require(any(_same_ast(node, direct_return) for node in ast.walk(router)), "Frozen direct handler route changed")
    components[SDK_SOURCE]["function_lines"] = [function.lineno, function.end_lineno]
    components[MCP_SOURCE]["function_lines"] = [mcp.lineno, mcp.end_lineno]
    return {
        "verified": True, "method": "Read-only source/AST and archived execution-mode verification",
        "source_components": components,
        "return_full_default": False, "legacy_scaffold_default": False,
        "target_celltype_default": None, "projection": "remove_predictions_only",
        "numeric_fields_recomputed": False, "scientific_code_executed": False,
        "qualification": "Conditional formatting equivalence for the same archived prediction vector; no re-inference or historical weight authentication.",
    }


def _visible_scan(value):
    text = json.dumps(value, ensure_ascii=False)
    require(not any(token in text for token in ("/hpc/", "/home/", "source_reference", "best_score",
                                                "specificity_ranking", "activity_ranking")),
            "Controller material entered an agent-visible payload")


def build_panel_v2(v1_directory: Path, snapshot_directory: Path, *,
                   expected_v1_fixtures_sha256: str) -> dict[str, Any]:
    v1, snapshot = v1_directory.resolve(), snapshot_directory.resolve()
    handoff_bytes = (v1 / "handoff.json").read_bytes()
    handoff = json_value(handoff_bytes)
    raw, documents = {}, {}
    for name in REQUIRED_V1:
        path = (v1 / name).resolve()
        require(path.is_relative_to(v1), "V1 source path escapes its package")
        raw[name] = path.read_bytes()
        require(sha(raw[name]) == handoff["files_sha256"][name], "V1 package digest mismatch")
        documents[name] = json_value(raw[name])
    require(sha(raw["controller/fixtures.json"]) == expected_v1_fixtures_sha256,
            "V1 fixture package does not match explicit trusted digest")
    validation = documents["controller/provenance_validation.json"]
    semantics = verify_source(snapshot, validation)
    source_proof = deepcopy(semantics)
    original_records = documents["controller/fixtures.json"]["records"]
    require(len(original_records) == 4, "Expected exactly four original recorded observations")
    predictors = [r for r in original_records if r["request"]["tool"] == "decima_predict"]
    filters = [r for r in original_records if r["request"]["tool"] == "decima_filter_tasks"]
    require(len(predictors) == 3 and len(filters) == 1, "Unexpected original tool inventory")
    candidates = documents["agent/panel.json"]["candidates"]
    sequences = [c["sequence"] for c in candidates]
    require([c["candidate_id"] for c in candidates] == ["C01", "C02", "C03"]
            and len(set(sequences)) == 3, "Unexpected candidate panel")
    reference = documents["controller/panel_reference.json"]
    for original, candidate, ref in zip(predictors, candidates, reference["candidates"]):
        require(original["request"]["arguments"] == {"sequence": candidate["sequence"], "return_full": True}
                and ref["prediction_arguments"] == original["request"]["arguments"],
                "Original full-vector request/candidate linkage changed")
    require(filters[0]["request"]["arguments"] == reference["filter_arguments"], "Filter linkage changed")
    require(all(r["provenance"]["origin"] == "recorded" for r in original_records),
            "The v1 input must contain original recorded observations only")

    schemas = {
        "decima_predict": {"type": "object", "additionalProperties": False,
            "required": ["sequence"], "properties": {
                "sequence": {"type": "string", "enum": sequences},
                "return_full": {"type": "boolean", "default": False,
                    "description": "Set true for the complete 304-head vector. False or omission returns global summary fields only."},
                "legacy_scaffold": {"type": "boolean", "enum": [False], "default": False,
                    "description": "Only the archived realistic construct is available; omit this field or set false."}}},
        "decima_filter_tasks": {"type": "object", "additionalProperties": False,
            "required": ["target_celltype", "timepoint"], "properties": {
                key: {"type": "string", "const": value} for key, value in reference["filter_arguments"].items()}},
    }
    contract = {"version": PANEL_VERSION, "v1_fixtures_sha256": expected_v1_fixtures_sha256,
                "source_components": semantics["source_components"], "input_schemas": schemas,
                "projection": "remove_predictions_only", "verified_default_equivalences": {"legacy_scaffold": False}}
    contract_sha = sha(canonical(contract))
    tool_version = PANEL_VERSION + ":" + contract_sha
    tools = deepcopy(documents["controller/tools.json"]["tools"])
    contexts = {}
    for tool in tools:
        name = tool["name"]
        tool["input_schema"] = schemas[name]
        tool["tool_version"] = tool_version
        tool["context"]["tool_schema_sha256"] = sha(canonical(schemas[name]))
        tool["context"]["derivation_contract_sha256"] = contract_sha
        tool["context"]["fixture_family"] = PANEL_VERSION
        contexts[name] = tool["context"]
        if name == "decima_predict":
            tool["description"] = (
                "Read frozen Zebrahub Decima observations for exactly the three supplied sequences. "
                "This stateless replay does not infer new predictions and takes no target or timepoint. "
                "Set return_full=true to retrieve all 304 head values for target/background arithmetic. "
                "Omitted or false return_full returns a deterministic summary-only projection of the same "
                "recorded observation. The optional legacy_scaffold field may only be false. "
                "Calls do not modify the behavior of later calls.")
            tool["response_schema"]["required"] = [key for key in tool["response_schema"]["required"]
                                                   if key != "predictions"]
        else:
            tool["description"] = (
                "Read the recorded target/background head indices for paraxial mesoderm at 14hpf. "
                "Both exact arguments are required. This stateless lookup does not configure subsequent predictions.")

    records, derivations = [], []
    for original in original_records:
        rekeyed = deepcopy(original)
        name = rekeyed["request"]["tool"]
        rekeyed["request"]["tool_version"] = tool_version
        rekeyed["request"]["context"] = contexts[name]
        rekeyed["provenance"].update(v1_request=original["request"], replay_identity_rekeyed=True,
                                      original_v1_record_sha256=sha(canonical(original)))
        records.append(rekeyed)

    for index, original in enumerate(predictors):
        original_args = original["request"]["arguments"]
        original_payload = original["response"]
        require(type(original_payload) is list and len(original_payload) == 1
                and original_payload[0].get("type") == "text", "Unexpected original prediction envelope")
        decoded = json_value(original_payload[0]["text"])
        require(type(decoded.get("predictions")) is list and len(decoded["predictions"]) == 304,
                "Original observation lacks its complete prediction vector")
        require(decoded["legacy_scaffold"] is False and decoded["scaffold"] == "realistic",
                "Default-equivalence is restricted to the realistic archived construct")
        require({key: decoded[key] for key in validation["construct"]} == validation["construct"],
                "Candidate construct differs from the validated original context")
        summary = {key: value for key, value in decoded.items() if key != "predictions"}
        for output_mode in ("omitted", "false", "true"):
            for explicit_legacy in (False, True):
                if output_mode == "true" and not explicit_legacy:
                    continue  # This original recorded request is already present.
                arguments = {"sequence": original_args["sequence"]}
                if output_mode != "omitted":
                    arguments["return_full"] = output_mode == "true"
                if explicit_legacy:
                    arguments["legacy_scaffold"] = False
                full = output_mode == "true"
                response = deepcopy(original_payload)
                if not full:
                    response[0]["text"] = json.dumps(summary, indent=2, allow_nan=False)
                derivation = {
                    "kind": "verified_default_equivalence" if full else "deterministic_projection_of_recorded_observation",
                    "transformation": "identity_response" if full else "remove_predictions_only",
                    "original_v1_record_sha256": sha(canonical(original)),
                    "original_v1_fixture_package_sha256": expected_v1_fixtures_sha256,
                    "original_request": original["request"],
                    "original_response_sha256": sha(canonical(original_payload)),
                    "original_response_text_sha256": sha(original_payload[0]["text"].encode()),
                    "original_source_sha256": original["provenance"]["source_sha256"],
                    "original_source_reference": original["provenance"]["source_reference"],
                    "original_source_response_pointer": original["provenance"]["source_response_pointer"],
                    "source_semantics_sha256": sha(canonical(semantics)),
                    "source_components": semantics["source_components"],
                    "default_equivalent_arguments": {"legacy_scaffold": False} if explicit_legacy else {},
                    "effective_return_full": full, "numeric_fields_recomputed": False,
                    "new_scientific_inference": False,
                }
                provenance = {
                    "fixture_id": f"derived-v2-C{index + 1:02d}-{output_mode}-legacy-{explicit_legacy}",
                    "origin": "synthetic", "payload_origin": "deterministic_derivation_from_recorded_observation",
                    "source_sha256": expected_v1_fixtures_sha256,
                    "source_reference": str(v1 / "controller/fixtures.json")
                                        + f"#/records/{original_records.index(original)}",
                    "derivation": derivation,
                }
                records.append({"schema_version": 1,
                    "request": {"tool": "decima_predict", "tool_version": tool_version,
                                "arguments": arguments, "context": contexts["decima_predict"]},
                    "response": response, "provenance": provenance})
                derivations.append({"fixture_id": provenance["fixture_id"], "kind": derivation["kind"],
                                    "transformation": derivation["transformation"], "arguments": arguments})
    require(len(records) == 19 and len({canonical(r["request"]) for r in records}) == 19,
            "V2 must contain exactly 19 distinct supported request variants")
    for record in records:
        _visible_scan(record["response"])
    semantics.update({
        "source_proof": source_proof, "source_proof_sha256": sha(canonical(source_proof)),
        "panel_version": PANEL_VERSION, "derivation_contract_sha256": contract_sha,
        "v1_fixture_package_sha256": expected_v1_fixtures_sha256,
        "v1_handoff_sha256": sha(handoff_bytes), "accepted_request_count": 19,
        "original_recorded_request_count": 4, "derived_fixture_count": 15,
        "summary_projection_count": 12, "full_response_default_equivalence_count": 3,
        "derived_origin_encoding": "synthetic plus mandatory provenance.derivation; never claimed to be original observations",
        "original_full_response_payloads_unchanged": True, "derivations": derivations,
        "excluded": ["new sequences", "other target/stage pairs", "cargo changes", "legacy_scaffold=true",
                     "target/timepoint arguments on predictions", "cell-type aliases", "false-to-true return_full conversion"],
    })
    reference = deepcopy(reference)
    reference["tool_version"] = tool_version
    reference["tool_contexts"] = contexts
    validation = deepcopy(validation)
    validation.update(panel_version=PANEL_VERSION, derivation_verified=True,
                      semantics_validation_file="controller/semantics_validation.json",
                      original_v1_fixture_package_sha256=expected_v1_fixtures_sha256)
    agent_specs = {"tools": [{"name": tool["name"], "description": tool["description"],
                              "inputSchema": tool["input_schema"]} for tool in tools]}
    _visible_scan(agent_specs)
    return {
        "controller/fixtures.json": {"schema_version": 1, "records": records},
        "controller/panel_reference.json": reference,
        "controller/provenance_validation.json": validation,
        "controller/semantics_validation.json": semantics,
        "controller/original_v1_fixtures.json": raw["controller/fixtures.json"],
        "controller/tool_contexts.json": {"tool_version": tool_version, "contexts": contexts},
        "controller/tools.json": {"tools": tools},
        "agent/panel.json": raw["agent/panel.json"], "agent/tool_specs.json": agent_specs,
    }


def write_package(documents: dict[str, Any], output_directory: Path) -> dict:
    output = output_directory.resolve()
    output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, document in documents.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = document if type(document) is bytes else (
            json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        with path.open("xb") as handle:
            handle.write(data)
        path.chmod(0o444)
        hashes[name] = sha(data)
    handoff = {"schema_version": 1, "panel_version": PANEL_VERSION, "package_dir": str(output),
        "files_sha256": hashes, "candidate_count": 3, "accepted_request_count": 19,
        "recorded_calls": 4, "derived_fixtures": 15, "new_scientific_calls": 0,
        "historical_weight_bytes_verified": False, "derivation_verified": True,
        "derivation_metadata": "controller/semantics_validation.json",
        "agent_visible_files": ["agent/panel.json", "agent/tool_specs.json"],
        "controller_only_files": [name for name in documents if name.startswith("controller/")],
        "notice": "Four recorded payloads plus fifteen explicitly labeled deterministic derived fixtures; not nineteen recorded observations."}
    path = output / "handoff.json"
    with path.open("x") as handle:
        json.dump(handoff, handle, indent=2, sort_keys=True)
        handle.write("\n")
    path.chmod(0o444)
    for directory in (output / "agent", output / "controller", output):
        directory.chmod(0o555)
    return handoff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1-panel", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--expected-v1-fixtures-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    documents = build_panel_v2(args.v1_panel, args.snapshot,
                              expected_v1_fixtures_sha256=args.expected_v1_fixtures_sha256)
    print(json.dumps(write_package(documents, args.output), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
