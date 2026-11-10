"""Synthetic reservation and frozen-input controls; no provider requests."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "scripts/reproducibility/launch_one.py"
SPEC = importlib.util.spec_from_file_location("budgeted_replay_launch", MODULE)
launch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launch)


def save(path, value):
    path.write_text(json.dumps(value))
    return path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def setup_manifest(tmp_path):
    fixture = save(tmp_path / "fixtures.json", {"schema_version": 1, "records": []})
    config = save(tmp_path / "config.json", {
        "fixture_package": {"path": str(fixture), "sha256": sha(fixture)},
        "budgets": {"max_cost_usd": 0.75}})
    paths = {"launcher": MODULE, "runtime": MODULE.with_name("run_replay.py"),
             "replay": MODULE.with_name("replay.py"), "runtime_config": config,
             "fixture_package": fixture,
             "tasks": save(tmp_path / "tasks.json", [{"id": "R1", "prompt": "synthetic"}]),
             "integration_evidence": save(tmp_path / "smoke.json", {"synthetic": True})}
    manifest = {"schema_version": 1, "mode": "bounded_frozen_observations",
                "offline_integration_passed": True, "max_total_usd": 1.5,
                "ledger_directory": str(tmp_path / "ledger"), "output_root": str(tmp_path / "runs"),
                "artifacts": {k: {"path": str(v), "sha256": sha(v)} for k, v in paths.items()},
                "attempts": [{"attempt_id": a, "task_id": "R1", "replicate_id": a,
                              "reserved_cost_usd": 0.75} for a in ("smoke1", "study1")],
                "enabled_attempt_ids": ["smoke1"]}
    return save(tmp_path / "launch.json", manifest), manifest


def test_local_tree_and_pinned_inputs(tmp_path):
    assert Path(launch.__file__).resolve() == MODULE
    path, manifest = setup_manifest(tmp_path)
    loaded, config = launch.validate_manifest(path, sha(path))
    assert loaded == manifest
    assert config["budgets"]["max_cost_usd"] == 0.75
    with pytest.raises(launch.LaunchError, match="digest"):
        launch.validate_manifest(path, "0" * 64)


@pytest.mark.parametrize("role", ["runtime_config", "fixture_package", "tasks", "integration_evidence"])
def test_changed_input_fails_before_reservation(tmp_path, role):
    path, manifest = setup_manifest(tmp_path)
    Path(manifest["artifacts"][role]["path"]).write_text("tampered")
    with pytest.raises(launch.LaunchError, match="artifact"):
        launch.launch_one(path, sha(path), "smoke1", live=True)
    assert not Path(manifest["ledger_directory"]).exists()


@pytest.mark.parametrize("mutation", [
    lambda m: m.update(offline_integration_passed=False),
    lambda m: m.update(max_total_usd=0.75),
    lambda m: m["attempts"][0].update(reserved_cost_usd=0.1),
    lambda m: m["attempts"][1].update(attempt_id="smoke1"),
    lambda m: m.update(enabled_attempt_ids=["unknown"]),
    lambda m: m.update(output_root="relative/path"),
])
def test_invalid_study_cannot_reserve(tmp_path, mutation):
    path, manifest = setup_manifest(tmp_path)
    mutation(manifest)
    save(path, manifest)
    with pytest.raises(launch.LaunchError):
        launch.validate_manifest(path, sha(path))
    assert not Path(manifest["ledger_directory"]).exists()


def test_study_attempts_disabled_and_live_not_implicit(tmp_path):
    path, _ = setup_manifest(tmp_path)
    with pytest.raises(launch.LaunchError, match="not enabled"):
        launch.launch_one(path, sha(path), "study1", live=True)
    with pytest.raises(launch.LaunchError, match="explicit live"):
        launch.launch_one(path, sha(path), "smoke1")


def test_full_reservation_survives_interruption_and_cannot_retry(tmp_path):
    path, manifest = setup_manifest(tmp_path)
    digest = sha(path)
    receipt = launch._reserve(manifest, digest, manifest["attempts"][0])
    assert receipt["reservation_status"] == "consumed_before_execution"
    with pytest.raises(launch.LaunchError, match="already reserved"):
        launch._reserve(manifest, digest, manifest["attempts"][0])
    launch._reserve(manifest, digest, manifest["attempts"][1])
    extra = {"attempt_id": "extra", "reserved_cost_usd": 0.75}
    with pytest.raises(launch.LaunchError, match="exhausted"):
        launch._reserve(manifest, digest, extra)


def test_modified_manifest_cannot_reuse_ledger(tmp_path):
    path, manifest = setup_manifest(tmp_path)
    launch._reserve(manifest, sha(path), manifest["attempts"][0])
    with pytest.raises(launch.LaunchError, match="another manifest"):
        launch._reserve(manifest, "f" * 64, manifest["attempts"][1])


def test_execution_uses_captured_prompts_and_source_after_checkout_changes(tmp_path, monkeypatch):
    path, manifest = setup_manifest(tmp_path)
    original = launch._validated_snapshot

    def captured(*args):
        m, config, blobs = original(*args)
        # Test-only runtime lets us observe exactly what source and prompt execute.
        blobs["runtime"] = b'def validate_config(c): pass\ndef run_attempt(c,p,*a,**k): return {"prompt":p,"snapshot_source":True}\n'
        Path(m["artifacts"]["tasks"]["path"]).write_text('[{"id":"R1","prompt":"changed"}]')
        Path(m["artifacts"]["runtime_config"]["path"]).write_text('{}')
        return m, config, blobs

    monkeypatch.setattr(launch, "_validated_snapshot", captured)
    result = launch.launch_one(path, sha(path), "smoke1", transport=object())
    assert result == {"prompt": "synthetic", "snapshot_source": True}


@pytest.mark.parametrize("cost", [True, -1, 0, "NaN", "Infinity", "bad"])
def test_invalid_cost_not_treated_as_capacity(cost):
    with pytest.raises(launch.LaunchError):
        launch._money(cost)
