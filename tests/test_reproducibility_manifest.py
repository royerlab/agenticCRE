"""Synthetic controls for offline staging; no biological or runtime results.

Load the exact worktree file, without importing agenticcre or sibling modules.
Run with PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 and --noconftest to avoid unrelated
repository scientific fixtures. Every supplied fixture/report below is a test
stand-in, including the controller-declared 'recorded' provenance in ready tests.
"""

import builtins
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts/reproducibility/prepare_study.py"
SPEC = importlib.util.spec_from_file_location("offline_study_manifest", MODULE_PATH)
study = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(study)
assert Path(study.__file__).resolve() == MODULE_PATH.resolve()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def read_manifest(output):
    return json.loads((output / "manifest.json").read_text(encoding="utf-8"))


def reseal(output):
    checksum = hashlib.sha256((output / "manifest.json").read_bytes()).hexdigest()
    (output / "manifest.sha256").write_text(checksum + "\n")
    return checksum


@pytest.fixture
def draft(tmp_path):
    private = tmp_path / "controller"
    private.mkdir()
    config = json.loads((ROOT / "scripts/reproducibility/configs/study.example.json").read_text())
    bank = private / "tasks.jsonl"
    bank.write_text("# synthetic task bank\n" + "\n".join(json.dumps({
        "id": task, "prompt": f"  {task}: literal unicode α\\n\nKeep this wording.  "
    }) for task in config["tasks"]) + "\n", encoding="utf-8")
    config["inputs"]["task_bank"] = str(bank)
    config_path = private / "config.json"
    write_json(config_path, config)
    return config, config_path, private / "snapshot"


@pytest.fixture
def configured(draft, tmp_path):
    """Fully specified synthetic metadata, except external runtime evidence."""
    config, config_path, output = draft
    for section in ("harness", "model", "runtime"):
        config[section].update(id=f"synthetic-test-{section}", version="test-v1",
                               settings={"synthetic_control": True}, settings_complete=True)
    config["harness"]["source_revision"] = "synthetic-test-revision"
    config["model"]["provider"] = "synthetic-test-provider"
    config["budgets"] = dict(max_turns=2, max_model_tokens=10, max_tool_calls=2,
                             timeout_seconds=10, max_cost_usd=0)
    config["interaction_policy"] = dict(clarification="test-decline", retry="test-manual", stop="test-budget")
    # This is simulated external provenance for validation, never real evidence.
    config["fixture_origin"] = "recorded"
    for group in study.SOURCE_GROUPS:
        source = config_path.parent / f"{group}.py"
        source.write_text("# synthetic test source; never executed\n")
        config["inputs"][group] = [str(source)]
    for role in study.INPUT_NAMES:
        if role in {"task_bank", "runtime_attestation"}:
            continue
        data = {"synthetic_test_control": True}
        if role in {"reference_schema", "run_record_schema"}:
            data.update(type="object", **{"$schema": "https://json-schema.org/draft/2020-12/schema"})
        if role == "runtime_contract":
            data.update(study.RUNTIME_CONTRACT)
        config["inputs"][role] = str(write_json(config_path.parent / f"{role}.json", data))
    config["isolation"] = {
        "agent_visible_paths": [str(tmp_path / "visible")],
        "controller_only_paths": [str(config_path.parent)],
        "attempt_workspace_root": str(tmp_path / "visible" / "attempts"),
    }
    write_json(config_path, config)
    return config, config_path, output


def attest(configured):
    config, config_path, output = configured
    preliminary = output.parent / "binding-draft"
    study.stage_study(config_path, preliminary)
    manifest = read_manifest(preliminary)
    report = {
        "schema_version": 1,
        "runtime_binding_sha256": manifest["runtime_binding_sha256"],
        "checks": {name: True for name in study.RUNTIME_CHECKS},
        "evidence_reference": "synthetic unit-test report; no real runtime executed",
    }
    report_path = write_json(config_path.parent / "attestation.json", report)
    config["inputs"]["runtime_attestation"] = str(report_path)
    write_json(config_path, config)
    return report, report_path


def test_exact_thirty_unique_independent_attempts_and_draft(draft):
    config, config_path, output = draft
    result = study.stage_study(config_path, output)
    manifest = read_manifest(output)
    attempts = manifest["planned_attempts"]
    assert len(attempts) == len({item["attempt_id"] for item in attempts}) == 30
    assert len({item["session_id"] for item in attempts}) == 30
    assert {task: sum(item["task_id"] == task for item in attempts) for task in config["tasks"]} == {
        "P1": 10, "Z3": 10, "L3": 10,
    }
    assert all(item["attempt"] == 1 and item["status"] == "not_executed" for item in attempts)
    assert manifest["snapshot_status"] == "candidate_draft"
    assert result["execution"] == dict(status="not_executed", executed_by_stager=False, imported_record_count=0)
    assert result["readiness"]["ready"] is False
    assert result["readiness"]["launch_ready"] is False
    assert result["readiness"]["scientific_validity"] == "not_assessed"
    assert manifest["configuration"] == config
    blockers = result["readiness"]["blockers"]
    for required in ("model.id", "model.settings", "budgets.max_model_tokens", "inputs.fixture_package",
                     "inputs.runtime_contract", "inputs.runtime_attestation", "runtime.settings"):
        assert required in blockers
    assert study.verify_study(output, result["manifest_sha256"])["integrity_verified"] is True


def test_verbatim_prompts_preserve_whitespace_unicode_and_newlines(draft):
    config, config_path, output = draft
    study.stage_study(config_path, output)
    manifest = read_manifest(output)
    for attempt in manifest["planned_attempts"]:
        expected = f"  {attempt['task_id']}: literal unicode α\\n\nKeep this wording.  "
        assert attempt["prompt"] == expected
        assert attempt["prompt_sha256"] == hashlib.sha256(expected.encode()).hexdigest()


def test_real_task_bank_prompts_are_not_rewritten(draft):
    config, config_path, output = draft
    bank = ROOT / "scripts/cre-designbench/tasks/tasks.jsonl"
    config["inputs"]["task_bank"] = str(bank)
    write_json(config_path, config)
    study.stage_study(config_path, output)
    bank_items = [json.loads(line) for line in bank.read_text().splitlines()
                  if line.strip() and not line.startswith("#")]
    expected = {item["id"]: item["prompt"] for item in bank_items}
    assert {item["task_id"]: item["prompt"] for item in read_manifest(output)["tasks"]} == {
        task: expected[task] for task in config["tasks"]}


@pytest.mark.parametrize("existing", ["snapshot", "empty", "broken_symlink"])
def test_refuses_all_existing_destinations(draft, existing):
    _, config_path, output = draft
    if existing == "snapshot":
        study.stage_study(config_path, output)
    elif existing == "empty":
        output.mkdir()
    else:
        output.symlink_to(output.parent / "missing", target_is_directory=True)
    before = (output / "manifest.json").read_bytes() if existing == "snapshot" else None
    with pytest.raises(study.StudyError, match="refusing overwrite"):
        study.stage_study(config_path, output)
    if before is not None:
        assert (output / "manifest.json").read_bytes() == before


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "10", None])
def test_invalid_repeats_rejected_before_writing(draft, value):
    config, config_path, output = draft
    config["n_repeats"] = value
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="n_repeats"):
        study.stage_study(config_path, output)
    assert not output.exists()


@pytest.mark.parametrize("tasks", [["not-in-bank"], ["P1", "P1"], [], ["../escape"]])
def test_invalid_or_unknown_task_ids(draft, tasks):
    config, config_path, output = draft
    config["tasks"] = tasks
    write_json(config_path, config)
    with pytest.raises(study.StudyError):
        study.stage_study(config_path, output)
    assert not output.exists()


@pytest.mark.parametrize("role", ["config", "task_bank", "fixture_package", "harness_sources.0",
                                   "grader_sources.0", "tool_schema", "reference_schema",
                                   "reference_answers", "run_record_schema", "task_checks", "runtime_contract"])
def test_all_declared_source_tampering_detected(configured, role):
    _, config_path, output = configured
    study.stage_study(config_path, output)
    artifact = read_manifest(output)["artifacts"][role]
    path = Path(artifact["source_path"])
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(study.StudyError, match="source artifact hash mismatch"):
        study.verify_study(output)


def test_snapshot_blob_tampering_detected(configured):
    _, config_path, output = configured
    study.stage_study(config_path, output)
    blob = output / read_manifest(output)["artifacts"]["fixture_package"]["snapshot_path"]
    blob.write_bytes(b"changed")
    with pytest.raises(study.StudyError, match="snapshot artifact hash mismatch"):
        study.verify_study(output)


def test_manifest_tampering_and_locally_resealed_metadata_rejected(draft):
    _, config_path, output = draft
    study.stage_study(config_path, output)
    manifest = read_manifest(output)
    manifest["planned_attempts"][0]["prompt"] = "improved prompt"
    write_json(output / "manifest.json", manifest)
    with pytest.raises(study.StudyError, match="manifest checksum mismatch"):
        study.verify_study(output)
    reseal(output)
    with pytest.raises(study.StudyError, match="derived metadata"):
        study.verify_study(output)


def test_external_pin_detects_manifest_and_seal_replacement(draft):
    _, config_path, output = draft
    initial = study.stage_study(config_path, output)["manifest_sha256"]
    path = output / "manifest.json"
    path.write_bytes(path.read_bytes() + b"\n")
    reseal(output)
    # Local seals alone cannot authenticate their own author; pin separately.
    assert study.verify_study(output)["digest_trust"] == "local_seal_only"
    with pytest.raises(study.StudyError, match="externally pinned"):
        study.verify_study(output, initial)


def test_removing_declared_artifact_cannot_bypass_verification(draft):
    _, config_path, output = draft
    study.stage_study(config_path, output)
    manifest = read_manifest(output)
    del manifest["artifacts"]["task_bank"]
    write_json(output / "manifest.json", manifest)
    reseal(output)
    with pytest.raises(study.StudyError, match="artifact roles"):
        study.verify_study(output)


@pytest.mark.parametrize("role", ["fixture_package", "reference_answers", "reference_schema", "task_checks", "grader_sources.0"])
def test_protected_inputs_cannot_be_agent_visible(configured, role):
    config, config_path, output = configured
    if role == "grader_sources.0":
        exposed = config["inputs"]["grader_sources"][0]
    else:
        exposed = config["inputs"][role]
    # Exposing an individual file is enough to fail, even with unresolved roots.
    config["isolation"] = dict(agent_visible_paths=[exposed], controller_only_paths=None)
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="agent-visible"):
        study.stage_study(config_path, output)
    assert not output.exists()


def test_symlink_alias_and_visible_snapshot_are_rejected(configured):
    config, config_path, output = configured
    fixture = Path(config["inputs"]["fixture_package"])
    alias = fixture.parent / "fixture-alias.json"
    alias.symlink_to(fixture)
    config["inputs"]["fixture_package"] = str(alias)
    config["isolation"] = dict(agent_visible_paths=[str(fixture)], controller_only_paths=None)
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="fixture_package must not"):
        study.stage_study(config_path, output)
    config["isolation"]["agent_visible_paths"] = [str(output)]
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="snapshot must not"):
        study.stage_study(config_path, output)


def test_failed_attempt_and_retry_remain_separate(draft):
    config, config_path, output = draft
    for attempt, status in [(1, "error"), (2, "completed")]:
        record = write_json(config_path.parent / f"attempt-{attempt}.json", {
            "synthetic_control": True, "terminal_status": status, "scientific_correctness": "unknown",
        })
        config["attempt_records"].append(dict(task_id="P1", replicate=1, attempt=attempt,
                                              terminal_status=status, origin="synthetic", record_path=str(record)))
    write_json(config_path, config)
    study.stage_study(config_path, output)
    manifest = read_manifest(output)
    assert manifest["planned_attempt_count"] == 30
    imported = manifest["imported_attempts"]
    assert [item["terminal_status"] for item in imported] == ["error", "completed"]
    assert len({item["attempt_id"] for item in imported}) == 2
    assert imported[1]["retry_of"] == imported[0]["attempt_id"]
    assert imported[0]["record_artifact"] != imported[1]["record_artifact"]
    assert manifest["execution"]["executed_by_stager"] is False
    assert manifest["readiness"]["scientific_validity"] == "not_assessed"


@pytest.mark.parametrize("attempts", [[2], [1, 1], [1, 3]])
def test_missing_failures_or_duplicate_retry_identity_rejected(draft, attempts):
    config, config_path, output = draft
    record = write_json(config_path.parent / "record.json", {"synthetic_control": True})
    config["attempt_records"] = [dict(task_id="P1", replicate=1, attempt=attempt, terminal_status="error",
                                       origin="synthetic", record_path=str(record)) for attempt in attempts]
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="earlier attempt|duplicate imported"):
        study.stage_study(config_path, output)


def test_supplied_settings_cannot_be_ready_without_runtime_evidence(configured):
    _, config_path, output = configured
    result = study.stage_study(config_path, output)
    assert result["readiness"]["blockers"] == ["inputs.runtime_attestation"]


def test_complete_snapshot_still_does_not_claim_launch_or_science(configured):
    _, config_path, output = configured
    attest(configured)
    result = study.stage_study(config_path, output)
    assert result["snapshot_status"] == "ready_snapshot"
    assert result["readiness"]["ready"] is True
    assert result["readiness"]["launch_ready"] is False
    assert result["readiness"]["runtime_isolation_certified_by_this_utility"] is False
    assert result["execution"]["executed_by_stager"] is False
    attempts = read_manifest(output)["planned_attempts"]
    assert len({item["workspace"] for item in attempts}) == 30
    assert not any(Path(item["workspace"]).exists() for item in attempts)


def test_runtime_evidence_bound_to_configuration(configured):
    config, config_path, output = configured
    attest(configured)
    config["model"]["version"] = "different-model-version"
    write_json(config_path, config)
    with pytest.raises(study.StudyError, match="binding"):
        study.stage_study(config_path, output)


def test_failed_runtime_checks_are_explicit_blockers(configured):
    _, config_path, output = configured
    report, report_path = attest(configured)
    report["checks"]["same_run_role_reports"] = False
    report["checks"]["all_scientific_backends_replaced"] = "true"
    write_json(report_path, report)
    result = study.stage_study(config_path, output)
    assert result["readiness"]["ready"] is False
    assert set(result["readiness"]["blockers"]) == {
        "runtime_attestation.checks.same_run_role_reports",
        "runtime_attestation.checks.all_scientific_backends_replaced",
    }


@pytest.mark.parametrize("section", ["model", "runtime", "harness"])
@pytest.mark.parametrize("settings", [{"explicit": None}, {}, None])
def test_incomplete_settings_not_ready(configured, section, settings):
    config, config_path, output = configured
    config[section]["settings"] = settings
    write_json(config_path, config)
    result = study.stage_study(config_path, output)
    assert f"{section}.settings" in result["readiness"]["blockers"]


@pytest.mark.parametrize("bad_json", ['{"x": NaN}', '{"x": 1e999}', '{"x": 1, "x": 2}'])
def test_non_json_or_duplicate_values_rejected(draft, bad_json):
    _, config_path, output = draft
    config_path.write_text(bad_json)
    with pytest.raises(study.StudyError, match="invalid JSON"):
        study.stage_study(config_path, output)
    assert not output.exists()


def test_cli_stage_verify_and_readiness_exit_codes(draft, capsys):
    _, config_path, output = draft
    assert study.main(["stage", "--config", str(config_path), "--output", str(output)]) == 0
    staged = json.loads(capsys.readouterr().out)
    assert study.main(["verify", "--snapshot", str(output), "--expected-sha256",
                       staged["manifest_sha256"], "--require-ready"]) == 2
    assert json.loads(capsys.readouterr().out)["integrity_verified"] is True
    assert study.main(["stage", "--config", str(config_path), "--output", str(output)]) == 1
    assert "refusing overwrite" in json.loads(capsys.readouterr().err)["error"]


def test_module_stages_without_scientific_network_or_launcher_imports(draft, monkeypatch):
    original_import = builtins.__import__
    forbidden = {"agenticcre", "torch", "claude_agent_sdk", "claude_sdk", "anthropic",
                 "openai", "requests", "http", "urllib", "socket", "subprocess"}

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in forbidden, f"forbidden runtime import: {name}"
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    isolated = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(isolated)
    _, config_path, output = draft
    result = isolated.stage_study(config_path, output)
    assert isolated.verify_study(output, result["manifest_sha256"])["integrity_verified"]
