"""Public ranking helpers reject invalid optimization records before picking winners."""

from copy import deepcopy
import math

import pytest

from agenticcre.sdk.tools.multi_init_tools import compare_candidates, rank_candidates
from agenticcre.sdk.tools.pareto_tools import rank_pareto


@pytest.mark.parametrize("bad", [
    {"gene": "failed", "final_score": 99, "error": "optimizer failed"},
    {"gene": "pending", "final_score": 99, "status": "pending"},
    {"gene": "cancelled", "final_score": 99, "status": "cancelled"},
    {"gene": "unverified", "final_score": 99, "status": "unverified_sequence"},
    {"gene": "failed_flag", "final_score": 99, "success": False},
    {"gene": "mcp_error", "final_score": 99, "is_error": True},
    {"gene": "numeric_success", "final_score": 99, "success": 0},
    {"gene": "numeric_error", "final_score": 99, "is_error": 1},
    {"gene": "numeric_mcp_error", "final_score": 99, "isError": 1},
    {"gene": "bad_optional", "final_score": 99, "target_mean": "NaN"},
    {"gene": "missing"},
    {"gene": "string", "final_score": "99"},
    {"gene": "bool", "final_score": True},
    {"gene": "nan", "final_score": float("nan")},
    {"gene": "infinite", "final_score": float("inf")},
    {"gene": "huge", "final_score": 10**400},
])
def test_rank_candidates_rejects_bad_row_without_mutating_input(bad):
    candidates = [{"gene": "good", "final_score": -1.5}, bad]
    before = deepcopy(candidates)
    with pytest.raises(ValueError):
        rank_candidates(candidates)
    assert candidates == before or (math.isnan(bad.get("final_score", 0)) and
                                    candidates[0] == before[0] and "rank" not in candidates[1])


def test_rank_candidates_preserves_signed_and_zero_scores_and_prior_rank():
    candidates = [{"gene": "negative", "final_score": -1, "rank": 8},
                  {"gene": "zero", "final_score": 0, "status": "designed"}]
    ranked = rank_candidates(candidates)
    assert [(r["gene"], r["rank"]) for r in ranked] == [("zero", 1), ("negative", 2)]
    assert rank_candidates(candidates, ascending=True)[0]["gene"] == "negative"
    assert candidates[0]["rank"] == 8 and "rank" not in candidates[1]
    with pytest.raises(ValueError, match="ascending"):
        rank_candidates(candidates, ascending="false")


def test_rank_candidates_keeps_distinct_large_integer_scores_ordered():
    lower = 2**53
    higher = lower + 1
    rows = [{"gene": "lower", "final_score": lower}, {"gene": "higher", "final_score": higher}]
    ranked = rank_candidates(rows)
    assert [r["gene"] for r in ranked] == ["higher", "lower"]
    compared = compare_candidates(rows)
    assert compared["best_score"] == higher
    assert compared["score_range"]["worst"] == lower


def test_compare_candidates_excludes_invalid_rows_with_reasons_and_keeps_zero():
    rows = [{"gene": "failed", "final_score": 99, "error": "failed"},
            {"gene": "missing"}, {"gene": "valid", "final_score": 0},
            {"gene": "signed", "final_score": -2}]
    before = deepcopy(rows)
    result = compare_candidates(rows)
    assert result["best_gene"] == "valid" and result["best_score"] == 0
    assert result["score_range"] == {"best": 0, "worst": -2}
    assert result["n_excluded"] == 2
    assert [r["index"] for r in result["excluded"]] == [0, 1]
    assert "missing final_score" in result["excluded"][1]["reason"]
    assert result["top_candidates"][0]["target_mean"] is None
    assert rows == before
    none_valid = compare_candidates(rows[:2])
    assert "error" in none_valid and none_valid["n_excluded"] == 2
    with pytest.raises(ValueError, match="top_k"):
        compare_candidates(rows, top_k=True)


@pytest.mark.parametrize("field,value", [
    ("target_mean", "NaN"), ("target_mean", float("nan")),
    ("background_mean", True), ("background_mean", -0.1),
    ("target_mean", 10**400),
])
def test_pareto_rejects_invalid_activity(field, value):
    row = {"seq_id": "invalid", "target_mean": 1, "background_mean": 0.1}
    row[field] = value
    with pytest.raises(ValueError, match=field):
        rank_pareto([row])


def test_pareto_rejects_failed_row_parameters_and_per_target_nonfinite():
    good = {"seq_id": "good", "target_mean": 1, "background_mean": 0}
    for bad in ({**good, "seq_id": "bad", "status": "pending"},
                {**good, "seq_id": "bad", "success": False},
                {**good, "seq_id": "bad", "is_error": 1},
                {**good, "seq_id": "bad", "per_target_T": {"x": "NaN"}}):
        with pytest.raises(ValueError):
            rank_pareto([good, bad])
    for kwargs in ({"target_floor": -1}, {"target_floor": "0.5"},
                   {"ratio_epsilon": 0}, {"ratio_epsilon": float("inf")}):
        with pytest.raises(ValueError):
            rank_pareto([good], **kwargs)


def test_pareto_zero_and_large_finite_per_target_values_do_not_mutate_input():
    rows = [{"seq_id": "zero", "target_mean": 0, "background_mean": 0,
             "per_target_T": {"a": 0, "b": 0}}]
    before = deepcopy(rows)
    result = rank_pareto(rows, target_floor=0)
    assert result["picks"]["max_activity"] == "zero"
    assert result["ranked"][0]["log_gap"] == 0
    assert rows == before
    large = [{"seq_id": "large", "target_mean": 1, "background_mean": 0,
              "per_target_T": {"a": 1e308, "b": 1e308}}]
    assert math.isfinite(rank_pareto(large)["ranked"][0]["dark_target_cutoff"])
    with pytest.raises(ValueError, match="exceeds finite range"):
        rank_pareto([{**rows[0], "target_mean": 1e308}], ratio_epsilon=1e308)
