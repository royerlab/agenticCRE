"""Preparation controls use synthetic source, vectors, and closeout only."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


panel = load("v2_preparation_panel_controls", ROOT / "tests/test_reproducibility_panel_v2.py")
source, prepared = panel.source, panel.prepared
v1 = load("v2_preparation_baseline", ROOT / "scripts/reproducibility/prepare_bounded.py")
v2 = load("v2_preparation", ROOT / "scripts/reproducibility/prepare_bounded_v2.py")


@pytest.fixture
def proposal(prepared, tmp_path):
    docs = panel.build(prepared)
    directory = tmp_path / "v2_panel"
    panel.v2.write_package(docs, directory)
    baseline = tmp_path / "baseline"
    v1.prepare(prepared[0], baseline)
    closeout = tmp_path / "closeout.json"
    closeout.write_text(json.dumps({"total_recorded_cost_usd": "3.002781", "unknown_charge_reservations_usd": 0}))
    yield directory, baseline, closeout, tmp_path / "v2_cohort"
    for item in (directory, directory / "agent", directory / "controller"):
        item.chmod(0o755)


def test_prepare_validates_full_fixture_envelope_and_freezes_unlaunched_proposal(proposal):
    panel_dir, baseline, closeout, destination = proposal
    before = {p.name: p.read_bytes() for p in baseline.iterdir() if p.is_file()}
    manifest = v2.prepare(*proposal)
    assert Path(v2.__file__).resolve() == ROOT / "scripts/reproducibility/prepare_bounded_v2.py"
    assert manifest["study_attempt_count"] == 30 and manifest["launch_enabled"] is False
    assert before == {p.name: p.read_bytes() for p in baseline.iterdir() if p.is_file()}
    for name, digest in manifest["files_sha256"].items():
        assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == digest
    config = json.loads((destination / "runtime_config.json").read_text())
    assert config["budgets"]["max_model_calls"] == 4
    assert config["budgets"]["max_output_tokens_per_call"] == 4096
    refs = json.loads((destination / "references.json").read_text())
    assert all(len(ref["full_vector_evidence_aliases"]) == 3 for ref in refs.values())
    control = json.loads((destination / "offline_validation.json").read_text())
    assert control["validated_fixture_requests"] == 19
    assert control["paid_model_calls"] == control["study_attempts_executed"] == 0
    budget = json.loads((destination / "additional_reservation_proposal.json").read_text())
    assert budget["additional_total_usd"] == "15.50"
    assert budget["combined_actual_plus_proposed_usd"] == "18.502781"
    with pytest.raises(FileExistsError):
        v2.prepare(*proposal)


def test_baseline_hash_change_rejected_before_new_cohort_is_written(proposal):
    _, baseline, _, destination = proposal
    with (baseline / "references.json").open("a") as handle:
        handle.write(" ")
    with pytest.raises(ValueError, match="digest mismatch"):
        v2.prepare(*proposal)
    assert not destination.exists()


@pytest.mark.parametrize("cost,unknown,affordable", [("3.002781", 0, True), ("8", 0, False), ("3", "0.01", False)])
def test_reservation_proposal_counts_new_capacity_and_unknown_prior_spend(cost, unknown, affordable):
    budget = v2.reservation_proposal({"total_recorded_cost_usd": cost, "unknown_charge_reservations_usd": unknown}, "synthetic.json", "f" * 64)
    assert budget["conditional_affordability_check"] is affordable
    assert budget["paid_launch_enabled"] is False
    assert budget["additional_total_usd"] == "15.50"


@pytest.mark.parametrize("cost", ["NaN", "Infinity", "-1"])
def test_invalid_prior_spend_cannot_justify_new_capacity(cost):
    with pytest.raises(ValueError, match="finite nonnegative"):
        v2.reservation_proposal({"total_recorded_cost_usd": cost, "unknown_charge_reservations_usd": 0}, "synthetic.json", "f" * 64)
