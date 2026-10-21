"""Acceptance checks catch mismatched controls and incomplete execution evidence."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/harness-comparison/audit_study.py"
SPEC = importlib.util.spec_from_file_location("study_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def write(path, value):
    path.write_text(json.dumps(value))


@pytest.fixture
def study(tmp_path):
    definition = {"tasks": ["P1"], "arms": ["on", "off"], "replicates": [0], "attempt": 1,
                  "model": "same-model", "effort": "xhigh", "max_turns": 60,
                  "max_budget_usd": 35, "timeout_seconds": 21000}
    write(tmp_path / "snapshot_manifest.json", {"files": {}})
    definition["snapshot_manifest_sha256"] = audit.digest(tmp_path / "snapshot_manifest.json")
    write(tmp_path / "study.json", definition)
    for arm in definition["arms"]:
        directory = tmp_path / "P1" / arm / "rep0/attempt0001"
        directory.mkdir(parents=True)
        (directory / "task_prompt.txt").write_text("Design a notochord enhancer.")
        (directory / "common_contract.txt").write_text("State assumptions and evidence.")
        (directory / "prompt.txt").write_text("Design a notochord enhancer. State assumptions and evidence.")
        write(directory / "provenance.json", {"source_sha256": "shared-source"})
        meta = {key: definition[key] for key in ("model", "effort", "max_turns", "max_budget_usd", "timeout_seconds")}
        meta.update(task_id="P1", arm=arm, rep=0, attempt=1, status="completed", total_cost_usd=1.25,
                    execution_profile="tool-only", optimizer_limits={"iters": "20", "inits": "2"},
                    sdk_result={"is_error": False, "subtype": "success"})
        for name, key in (("task_prompt.txt", "task_prompt_sha256"), ("common_contract.txt", "common_contract_sha256"),
                          ("prompt.txt", "prompt_sha256"), ("provenance.json", "provenance_sha256")):
            meta[key] = audit.digest(directory / name)
        write(directory / "run_meta.json", meta)
        options = {key: meta[key] for key in ("model", "effort", "max_turns", "max_budget_usd")}
        options.update(setting_sources=[], plugins=[], add_dirs=[],
                       roles={"biologist": {}} if arm == "on" else {},
                       allowed_tools=["mcp__prediction__*", "ToolSearch"] + (["Task", "mcp__synthesis__record_step"] if arm == "on" else []))
        write(directory / "effective_options.json", options)
        write(directory / "design_result.json", {"metadata": {"data_preflight": {"available": True}}})
        write(directory / "raw_tool_calls.json", [])
        (directory / "raw_messages.jsonl").write_text('{"type":"ResultMessage"}\n')
        (directory / "final_text.txt").write_text("An evidence-backed limitation, subject to review.")
        write(directory / "evaluation.json", {"task_outcome": {"status": "pending_review"}})
    return tmp_path


def cell_path(root, arm="off"):
    return root / "P1" / arm / "rep0/attempt0001"


def change(root, name, **values):
    path = cell_path(root) / name
    data = json.loads(path.read_text())
    data.update(values)
    write(path, data)


def codes(result):
    return {i["code"] for row in result["cells"] for i in row["issues"]}


def test_matched_execution_does_not_invent_biological_success(study):
    result = audit.audit_study(study)
    assert result["status"] == "ready_for_orchestrator_review"
    assert result["matched_pairs"][0]["mismatched_controls"] == []
    assert all(row["scientific_outcome"] == "pending_review" for row in result["cells"])
    assert result["known_cost_usd"] == 2.5


def test_sdk_budget_failure_is_recorded_outcome_not_missing_run(study):
    change(study, "run_meta.json", status="failed", sdk_result={"is_error": True, "subtype": "error_max_budget_usd"})
    result = audit.audit_study(study)
    assert result["status"] == "ready_for_orchestrator_review"
    assert result["cells"][1]["process_status"] == "failed"


def test_changed_budget_and_scientific_inventory_are_flagged(study):
    change(study, "run_meta.json", max_budget_usd=70)
    change(study, "effective_options.json", allowed_tools=["mcp__analysis__*", "ToolSearch"])
    result = audit.audit_study(study)
    assert result["status"] == "needs_review"
    assert set(result["matched_pairs"][0]["mismatched_controls"]) == {"max_budget_usd", "scientific_inventory"}
    assert "effective_option_mismatch" in codes(result)


def test_false_completion_and_missing_final_artifacts_are_flagged(study):
    change(study, "run_meta.json", sdk_result=None)
    (cell_path(study) / "design_result.json").unlink()
    result = audit.audit_study(study)
    assert {"unverified_sdk_completion", "missing_terminal_artifacts"} <= codes(result)
    assert result["cells"][1]["capture_status"] == "incomplete"


def test_running_is_pending_and_does_not_require_final_artifacts(study):
    change(study, "run_meta.json", status="running", sdk_result=None)
    (cell_path(study) / "design_result.json").unlink()
    result = audit.audit_study(study)
    assert result["status"] == "pending"
    assert result["terminal_cells"] == 1


def test_runtime_asset_failure_is_flagged_but_ordinary_tool_error_is_not(study):
    call_file = cell_path(study) / "raw_tool_calls.json"
    write(call_file, [{"tool_output": {"error": "Cell type not found"}, "is_error": True}])
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"
    write(call_file, [{"tool_output": {"error": "No such file or directory: data/minimal_promoters.fa"}}])
    assert "missing_runtime_reference" in codes(audit.audit_study(study))


def test_off_roles_or_repository_settings_are_not_accepted(study):
    change(study, "effective_options.json", roles={"biologist": {}}, setting_sources=["project"])
    assert {"off_harness_leak", "ambient_instruction_exposure"} <= codes(audit.audit_study(study))


def test_preserved_invalid_pilot_cannot_become_ready(study):
    write(study / "protocol_deviation.json", {"reason": "Setup failure"})
    result = audit.audit_study(study)
    assert result["status"] == "needs_review"
    assert result["issues"][0]["code"] == "study_protocol_deviation"


def test_modified_prompt_is_detected_even_if_metadata_still_matches(study):
    (cell_path(study) / "prompt.txt").write_text("Secret extra instructions")
    assert "artifact_hash_mismatch" in codes(audit.audit_study(study))


def pin_cli(study, timeout="14400000"):
    definition = json.loads((study / "study.json").read_text())
    definition.update(cli_executable={"path": "/fixed/claude", "sha256": "fixed-digest", "size_bytes": 10},
                      execution={"mcp_timeout_ms": 14400000})
    write(study / "study.json", definition)
    for arm in ["on", "off"]:
        directory = cell_path(study, arm)
        options = json.loads((directory / "effective_options.json").read_text())
        options.update(cli_executable=definition["cli_executable"], cli_version="2.1.291")
        write(directory / "effective_options.json", options)
        meta = json.loads((directory / "run_meta.json").read_text())
        meta["selected_environment"] = {k: timeout for k in audit.TIMEOUT_KEYS}
        write(directory / "run_meta.json", meta)


def test_source_or_pinned_cli_drift_requires_review(study):
    pin_cli(study)
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"
    change(study, "effective_options.json", cli_executable={"path": "/changed/claude", "sha256": "new-digest", "size_bytes": 11})
    change(study, "provenance.json", source_sha256="different-source")
    result = audit.audit_study(study)
    assert "pinned_cli_mismatch" in codes(result)
    assert {"source_sha256", "cli_executable"} <= set(result["matched_pairs"][0]["mismatched_controls"])


def test_matching_but_wrong_timeout_is_rejected(study):
    pin_cli(study, timeout="1800000")
    assert "declared_timeout_environment" in audit.audit_study(study)["matched_pairs"][0]["mismatched_controls"]


def pin_output_limit(study, actual="100000"):
    definition = json.loads((study / "study.json").read_text())
    definition.setdefault("execution", {}).update(max_mcp_output_tokens=100000, MAX_MCP_OUTPUT_TOKENS=100000)
    write(study / "study.json", definition)
    for arm in ["on", "off"]:
        for name in ["run_meta.json", "effective_options.json"]:
            path = cell_path(study, arm) / name
            data = json.loads(path.read_text())
            data.setdefault("selected_environment", {})[audit.OUTPUT_LIMIT_KEY] = actual
            write(path, data)


def test_declared_output_limit_must_reach_process_and_sdk(study):
    pin_output_limit(study)
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"
    change(study, "effective_options.json", selected_environment={})
    result = audit.audit_study(study)
    assert "declared_output_limit_mismatch" in codes(result)
    assert "output_limit_environment" in result["matched_pairs"][0]["mismatched_controls"]


def test_matching_but_wrong_output_limits_are_rejected(study):
    pin_output_limit(study, actual="25000")
    result = audit.audit_study(study)
    assert result["status"] == "needs_review"
    assert "declared_output_limit_mismatch" in codes(result)
    assert all(len([i for i in c["issues"] if i["code"] == "declared_output_limit_mismatch"]) == 2
               for c in result["cells"])


def test_conflicting_declared_output_limit_aliases_are_rejected(study):
    pin_output_limit(study)
    definition = json.loads((study / "study.json").read_text())
    definition["execution"]["MAX_MCP_OUTPUT_TOKENS"] = 25000
    write(study / "study.json", definition)
    result = audit.audit_study(study)
    assert "conflicting_output_limit" in {i["code"] for i in result["issues"]}


SPILL = ("Error: result (54,873 characters across 1,133 lines) exceeds maximum allowed tokens. "
         "Output has been saved to /synthetic/tool-results/result.txt.\nFormat: Plain text")


@pytest.mark.parametrize("envelope", ["direct", "mcp", "json_mcp"])
def test_cli_spill_is_delivery_failure_despite_false_error_flag_and_later_recovery(study, envelope):
    output = SPILL
    if envelope != "direct":
        output = {"content": [{"type": "text", "text": SPILL}], "isError": False}
    if envelope == "json_mcp":
        output = json.dumps(output)
    write(cell_path(study) / "raw_tool_calls.json", [
        {"tool_name": "mcp__optimization__decima_optimize_seeds_wait", "tool_output": output, "is_error": False},
        {"tool_name": "mcp__optimization__decima_optimize", "tool_output": {"best_sequence": "ACGT" * 50}, "is_error": False},
    ])
    result = audit.audit_study(study)
    assert result["status"] == "needs_review"
    assert "tool_result_delivery_failure" in codes(result)


def test_spill_quoted_in_scientific_metadata_is_not_a_new_delivery_failure(study):
    write(cell_path(study) / "raw_tool_calls.json", [
        {"tool_output": {"metadata": {"note": SPILL}, "best_sequence": "ACGT" * 50}}
    ])
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"


def pin_result_size(study, actual="200000", metadata=True):
    definition = json.loads((study / "study.json").read_text())
    definition.setdefault("execution", {})["mcp_max_result_size_chars"] = 200000
    write(study / "study.json", definition)
    for arm in ["on", "off"]:
        for name in ["run_meta.json", "effective_options.json"]:
            path = cell_path(study, arm) / name
            data = json.loads(path.read_text())
            data.setdefault("selected_environment", {})[audit.RESULT_SIZE_KEY] = actual
            if name == "effective_options.json" and metadata:
                data["declared_mcp_tool_metadata"] = {audit.RESULT_SIZE_META: 200000}
            write(path, data)


def test_result_size_must_be_pinned_in_both_environments_and_tool_metadata(study):
    pin_output_limit(study)
    pin_result_size(study)
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"
    change(study, "effective_options.json", declared_mcp_tool_metadata={})
    result = audit.audit_study(study)
    assert "declared_tool_metadata_mismatch" in codes(result)
    assert "declared_mcp_tool_metadata" in result["matched_pairs"][0]["mismatched_controls"]


def test_matching_wrong_result_size_environment_is_rejected(study):
    pin_result_size(study, actual="50000")
    result = audit.audit_study(study)
    assert result["status"] == "needs_review"
    assert "declared_result_size_mismatch" in codes(result)


@pytest.mark.parametrize("prefix", ["<persisted-output>", "<truncated-output>"])
def test_native_preview_or_truncation_requires_review(study, prefix):
    write(cell_path(study) / "raw_tool_calls.json", [
        {"tool_output": prefix + "\nOnly a preview follows.\n" + "ACGT" * 50, "is_error": False}
    ])
    assert "tool_result_delivery_failure" in codes(audit.audit_study(study))


def test_ordinary_output_mentioning_preview_is_not_a_delivery_failure(study):
    write(cell_path(study) / "raw_tool_calls.json", [
        {"tool_output": "The previous <persisted-output> warning was handled; this is a complete result."}
    ])
    assert audit.audit_study(study)["status"] == "ready_for_orchestrator_review"
