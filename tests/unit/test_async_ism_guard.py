"""Unit tests for the async-ISM fire-and-forget guard (ism_guard.detect_uncollected_ism)."""
from agenticcre.ism_guard import detect_uncollected_ism, _extract_run_id

SEEDS = "mcp__optimization__decima_optimize_seeds"
WAIT = "mcp__optimization__decima_optimize_seeds_wait"


def _seeds_result_list(run_id):
    # SDK list-of-content-blocks form (most common in real query() runs)
    return [{"type": "text", "text": f'{{"run_id": "{run_id}", "status": "submitted", "csv_paths": []}}'}]


def test_uncollected_when_seeds_not_waited():
    calls = [{"tool_name": SEEDS, "tool_input": {"seeds": []}, "tool_output": _seeds_result_list("mhb_abc123")}]
    assert detect_uncollected_ism(calls) == ["mhb_abc123"]


def test_collected_when_matching_wait():
    calls = [
        {"tool_name": SEEDS, "tool_output": _seeds_result_list("mhb_abc123")},
        {"tool_name": WAIT, "tool_input": {"run_id": "mhb_abc123"}},
    ]
    assert detect_uncollected_ism(calls) == []


def test_partial_collection_reports_only_unwaited():
    calls = [
        {"tool_name": SEEDS, "tool_output": _seeds_result_list("run_A")},
        {"tool_name": SEEDS, "tool_output": _seeds_result_list("run_B")},
        {"tool_name": WAIT, "tool_input": {"run_id": "run_A"}},
    ]
    assert detect_uncollected_ism(calls) == ["run_B"]


def test_failed_seeds_submission_not_counted():
    # A failed decima_optimize_seeds returns no run_id -> nothing to wait on.
    calls = [{"tool_name": SEEDS, "tool_output": [{"type": "text", "text": '{"error": "boom"}'}]}]
    assert detect_uncollected_ism(calls) == []


def test_hand_rolled_sbatch_not_caught_by_guard():
    # The guard only covers the built-in decima_optimize_seeds path (by design);
    # hand-rolled Bash sbatch is covered by the prompt rule, not this detector.
    calls = [{"tool_name": "Bash", "tool_input": {"command": "sbatch run_ism.sbatch"}, "tool_output": "Submitted batch job 34667043"}]
    assert detect_uncollected_ism(calls) == []


def test_extract_run_id_from_str_and_dict_forms():
    assert _extract_run_id('{"run_id": "x1"}') == "x1"
    assert _extract_run_id({"run_id": "x2"}) == "x2"
    assert _extract_run_id([{"type": "text", "text": '{"run_id":"x3"}'}]) == "x3"
    assert _extract_run_id(None) is None
    assert _extract_run_id("no id here") is None
