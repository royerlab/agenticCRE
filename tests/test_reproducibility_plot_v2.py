"""Synthetic summary controls for figure denominators and missingness."""

from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("bounded_plot_v2", ROOT / "scripts/reproducibility/plot_bounded_v2.py")
plot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plot)


def summary():
    rows = []
    for i in range(3):
        row = {"attempt_id": f"a{i}", "task_id": "R1", "replicate_id": f"r{i}", "record_status": "accepted"}
        row.update({field: True for field, _ in plot.MEASURES})
        row["answer_status"] = "valid"
        rows.append(row)
    rows[1].update(answer_status="invalid", decision_correct=None, scores_correct=None, strict_raw_json_compliance=False)
    rows[2].update(record_status="missing_result")  # Even malformed stale True flags must not count.
    return {"study_id": "synthetic-only", "answer_extraction_policy": plot.POLICY,
            "scheduled_attempts": 3, "attempt_rows": rows,
            "tasks": {"R1": {"scheduled_attempts": 3, "agreement": {
                "matching_pairs": 0, "comparable_pairs": 0, "not_comparable_pairs": 3, "all_pairs": 3}}}}


def test_missing_is_unavailable_and_never_inflates_checks():
    data = plot.figure_data(summary())
    assert data["tasks"]["R1"]["scheduled_attempts"] == 3
    assert data["tasks"]["R1"]["counts"]["decision_correct"] == 1
    assert data["attempts"][1]["checks"]["answer_status"] is False
    assert data["attempts"][1]["checks"]["decision_correct"] is None
    assert all(value is None for value in data["attempts"][2]["checks"].values())
    assert data["tasks"]["R1"]["agreement"]["matching_over_comparable"] is None


def test_agreement_preserves_all_pairs_and_does_not_require_correctness():
    source = summary()
    source["attempt_rows"][1].update(answer_status="valid", decision_correct=False)
    source["tasks"]["R1"]["agreement"].update(matching_pairs=1, comparable_pairs=1, not_comparable_pairs=2)
    pairs = plot.figure_data(source)["tasks"]["R1"]["agreement"]
    assert pairs["matching_over_comparable"] == 1
    assert pairs["matching_pairs"] == 1 and pairs["all_pairs"] == 3
    assert pairs["not_comparable_pairs"] == 2


@pytest.mark.parametrize("mutation", [
    lambda s: s.update(answer_extraction_policy="v1"),
    lambda s: s.update(scheduled_attempts=2),
    lambda s: s["attempt_rows"][1].update(attempt_id="a0"),
    lambda s: s["tasks"]["R1"].update(scheduled_attempts=2),
    lambda s: s["tasks"]["R1"]["agreement"].update(not_comparable_pairs=0),
    lambda s: s["tasks"]["R1"]["agreement"].update(matching_pairs=1),
])
def test_incompatible_policy_or_denominator_fails_closed(mutation):
    source = deepcopy(summary())
    mutation(source)
    with pytest.raises(ValueError):
        plot.figure_data(source)
