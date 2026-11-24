"""Objective-mode strictness and honest score reporting.

Covers the batch-1 fixes to the zebrafish Decima objective path:

- an unrecognised ``objective_mode`` raises instead of silently scoring as
  ``simple`` (which mislabelled the run in every downstream report);
- ``hybrid_ratio`` and ``hybrid_weighted_ratio`` select the same objective;
- ``best_score`` is the trajectory peak, not the final round;
- ``best_seed`` is keyed on ``best_score`` (the key decima_optimize actually
  returns) and is withheld when arms used different objectives.

All tests run without a GPU: the pure helpers are called on an uninitialised
instance, as tests/unit/test_objective_sweep.py already does.
"""

import asyncio
import json

import numpy as np
import pandas as pd
import pytest

from tests.grelu_stub import ensure_grelu

from agenticcre.tools import zebrafish_decima_tools as zdt
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Resolved at call time, not import time, so that against pre-fix code each
# test fails on its own assertion instead of the whole module erroring at
# collection (which would not show that each test detects its own defect).
ISM_OBJECTIVE_MODES = getattr(zdt, "ISM_OBJECTIVE_MODES", frozenset())


def _designer():
    # _compute_objective is pure (no model load); instantiate without __init__.
    return ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)


# ---------------------------------------------------------------------------
# (a) unrecognised objective_mode must raise, naming the offending value
# ---------------------------------------------------------------------------

def test_unknown_objective_mode_is_not_in_the_whitelist():
    assert "loggap" not in ISM_OBJECTIVE_MODES
    assert "log-gap" not in ISM_OBJECTIVE_MODES
    assert "bent_mingap" not in ISM_OBJECTIVE_MODES


def test_optimize_sequence_raises_on_unknown_objective_mode():
    """The guard must fire before any model load or GPU work.

    Pre-fix this call fell through to the cascade's else-branch and scored the
    run as `simple` while labelling it 'loggap'.
    """
    d = _designer()

    with pytest.raises(ValueError, match="loggap"):
        ZebrafishDecimaTools.optimize_sequence(
            d,
            start_sequence="ACGT" * 50,
            target_celltype="midbrain hindbrain boundary",
            objective_mode="loggap",
        )


def test_unknown_objective_mode_error_lists_supported_modes():
    d = _designer()

    with pytest.raises(ValueError) as excinfo:
        ZebrafishDecimaTools.optimize_sequence(
            d,
            start_sequence="ACGT" * 50,
            target_celltype="notochord",
            objective_mode="definitely_not_a_mode",
        )

    msg = str(excinfo.value)
    assert "log_gap" in msg and "simple" in msg


# ---------------------------------------------------------------------------
# (b) `simple` still works — proving the cascade's else-branch survived
# ---------------------------------------------------------------------------

def test_simple_is_whitelisted_and_still_means_target_minus_background():
    assert "simple" in ISM_OBJECTIVE_MODES

    d = _designer()
    preds = np.array([4.0, 2.0, 1.0, 3.0])
    score, t, b = d._compute_objective(
        preds, np.array([0, 1]), np.array([2, 3]), objective_mode="simple"
    )
    assert t == pytest.approx(3.0)
    assert b == pytest.approx(2.0)
    assert score == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# (c) both hybrid spellings resolve to the same objective
# ---------------------------------------------------------------------------

def test_both_hybrid_spellings_are_accepted():
    assert "hybrid_ratio" in ISM_OBJECTIVE_MODES
    assert "hybrid_weighted_ratio" in ISM_OBJECTIVE_MODES


def test_both_hybrid_spellings_score_identically():
    d = _designer()
    preds = np.array([3.0, 1.0, 0.5, 0.5])
    a, _, _ = d._compute_objective(
        preds, np.array([0, 1]), np.array([2, 3]), objective_mode="hybrid_ratio"
    )
    b, _, _ = d._compute_objective(
        preds, np.array([0, 1]), np.array([2, 3]),
        objective_mode="hybrid_weighted_ratio",
    )
    assert a == pytest.approx(b)


def test_hybrid_ratio_selects_the_hybrid_branch_not_the_simple_fallback():
    """Pre-fix, `use_hybrid_ratio` matched only "hybrid_weighted_ratio", so
    "hybrid_ratio" fell through the whole cascade and was scored as T - B."""
    preds = np.array([3.0, 1.0, 0.5, 0.5])
    d = _designer()

    hybrid, t, b = d._compute_objective(
        preds, np.array([0, 1]), np.array([2, 3]), objective_mode="hybrid_ratio"
    )
    simple = t - b

    # T/(B+eps) = 2.0/0.6 = 3.33 vs T-B = 1.5 — the two must not coincide,
    # otherwise this test could not detect the fallthrough.
    assert hybrid != pytest.approx(simple)


# ---------------------------------------------------------------------------
# (d) best_score is the trajectory peak, not the final round
# ---------------------------------------------------------------------------

ELEMENT_LEN = 8


def _run_ism_with_declining_oracle(monkeypatch, target_scores, **kwargs):
    """Drive the REAL optimize_sequence loop against a mocked oracle.

    The loop imports `grelu.sequence.mutate`, which plain-pip CI does not
    install. The oracle itself is mocked, but the mutation helper is real. Where
    gReLU is absent, `tests.grelu_stub` supplies `mutate`, transcribed from
    gReLU and checked against it, so the loop runs unchanged.

    A previous version of this test reimplemented the peak rule inside the test
    file, which could not fail if the source was wrong. This drives the actual
    loop instead. The oracle returns a target value that rises then falls with
    each successive round, so best_score must be the peak and NOT the final
    round.

    Task axis: index 0 = target, indices 1-2 = background.
    """
    ensure_grelu()  # real gReLU where installed, else the stand-in

    d = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    d.tss_offset = 0
    d.minimal_promoter_seq = ""

    task_df = pd.DataFrame(
        {
            "zebrafish_anatomy_ontology_class_fine": ["notochord", "brain", "heart"],
            "timepoint": ["16hpf"] * 3,
        }
    )
    d.task_df = task_df

    monkeypatch.setattr(d, "_load_model", lambda: None, raising=False)
    # Bypass genome fetch: with tss_offset=0 the "full" sequence IS the element,
    # so the loop's mutate/slice arithmetic is unchanged.
    monkeypatch.setattr(
        d, "_place_sequence", lambda seq, *a, **kw: seq, raising=False
    )

    # One prediction vector per round, consumed in order; the last value is
    # reused if the loop runs more rounds than we supplied.
    #
    # `target_scores` is indexed by CANDIDATE call, not by raw call. Before the
    # loop, optimize_sequence scores the unmutated seed once, so that the
    # trajectory's row 0 is the seed rather than a one-base mutant. That call is
    # not a candidate: counting it would shift every round's schedule by one
    # position and silently move which round holds the peak. The seed reads the
    # first value and does not advance the schedule.
    calls = {"n": 0}

    def fake_predict(element_sequence=None, cargo_seq=None, *a, **kw):
        candidate_index = max(calls["n"] - 1, 0)
        i = min(candidate_index, len(target_scores) - 1)
        # Every mutation inside a round sees the same value, so the round's
        # score is deterministic; advance only once per element-length sweep.
        val = target_scores[i]
        calls["n"] += 1
        return np.array([val, 0.0, 0.0])

    monkeypatch.setattr(d, "predict_activity", fake_predict, raising=False)

    return ZebrafishDecimaTools.optimize_sequence(
        d,
        start_sequence="A" * ELEMENT_LEN,
        target_celltype="notochord",
        timepoint="16hpf",
        verbose=False,
        **kwargs,
    )


def test_best_score_is_the_trajectory_peak_not_the_final_round(monkeypatch):
    """Pre-fix, best_score/best_sequence were the FINAL round's values, so a run
    that peaked and then declined reported the declined sequence as its best."""
    # Round 1 sweeps see 1.0, round 2 sees 5.0, round 3 sees 0.5.
    per_round = [1.0] * (ELEMENT_LEN * 3) + [5.0] * (ELEMENT_LEN * 3) + [0.5] * (ELEMENT_LEN * 3)

    res = _run_ism_with_declining_oracle(
        monkeypatch, per_round, max_iterations=3,
        objective_mode="target_only", early_stopping_patience=1000,
    )

    assert res["best_score"] == pytest.approx(5.0)
    assert res["final_round_score"] == pytest.approx(0.5)
    assert res["best_score"] > res["final_round_score"]
    assert res["best_sequence"] != res["final_round_sequence"]
    assert res["best_round"] == 2


def test_result_always_carries_objective_mode(monkeypatch):
    """A missing objective_mode key used to be how a silent `simple` run hid."""
    per_round = [1.0] * (ELEMENT_LEN * 4)
    for mode in ("simple", "log_gap", "target_only"):
        res = _run_ism_with_declining_oracle(
            monkeypatch, per_round, max_iterations=1, objective_mode=mode,
        )
        assert res["objective_mode"] == mode


# ---------------------------------------------------------------------------
# (e) best_seed selection in the MCP layer
# ---------------------------------------------------------------------------

def _run_wait(seed_results):
    """Drive decima_optimize_seeds_wait_mcp over pre-baked seed results.

    Tasks must be created INSIDE the running loop. An earlier version built
    them with ensure_future() at module scope and drove them with
    get_event_loop().run_until_complete(), which passed in isolation but failed
    once another test in the suite had already touched the global loop.
    """
    from agenticcre.mcp import optimization_server as srv

    run_id = "test_run"

    async def _drive():
        async def _fake(result):
            return result

        srv._pending_seed_tasks[run_id] = [
            asyncio.create_task(_fake(r)) for r in seed_results
        ]
        srv._pending_seed_meta[run_id] = {
            "n_seeds": len(seed_results),
            "target_celltype": "notochord",
            "csv_paths": [f"seed_{i}.csv" for i in range(len(seed_results))],
            "seeds": seed_results,
        }
        # @tool wraps the coroutine in an SdkMcpTool; .handler is the callable.
        return await srv.decima_optimize_seeds_wait_mcp.handler({"run_id": run_id})

    raw = asyncio.run(_drive())
    return json.loads(raw["content"][0]["text"])


def test_best_seed_is_the_argmax_on_best_score_within_one_objective():
    """Pre-fix this keyed on "final_score", which decima_optimize never
    returns, so every arm scored 0 and the FIRST arm always won."""
    out = _run_wait([
        {"best_sequence": "ACGT", "best_score": 0.4, "objective_mode": "log_gap"},
        {"best_sequence": "ACGT", "best_score": 1.9, "objective_mode": "log_gap"},
        {"best_sequence": "ACGT", "best_score": 1.1, "objective_mode": "log_gap"},
    ])

    assert out["best_seed"] is not None
    assert out["best_seed"]["best_score"] == pytest.approx(1.9)
    assert out["best_seed"]["seed"] == 1  # not seed 0
    assert "best_seed_per_objective" not in out


def test_best_seed_is_withheld_when_arms_used_different_objectives():
    out = _run_wait([
        {"best_sequence": "ACGT", "best_score": 1.2, "objective_mode": "log_gap"},
        {"best_sequence": "ACGT", "best_score": 6.8, "objective_mode": "simple"},
        {"best_sequence": "ACGT", "best_score": 7.4, "objective_mode": "target_only"},
    ])

    assert out["best_seed"] is None
    per_obj = out["best_seed_per_objective"]
    assert set(per_obj) == {"log_gap", "simple", "target_only"}
    assert per_obj["log_gap"]["best_score"] == pytest.approx(1.2)
    assert "different objectives" in out["ranking_note"]


def test_best_seed_falls_back_to_final_score_when_present():
    out = _run_wait([
        {"best_sequence": "ACGT", "final_score": 0.2, "objective_mode": "log_gap"},
        {"best_sequence": "ACGT", "final_score": 2.5, "objective_mode": "log_gap"},
    ])
    assert out["best_seed"]["final_score"] == pytest.approx(2.5)


def test_arms_that_errored_are_excluded_from_ranking():
    out = _run_wait([
        {"error": "No tasks found for notochord at 18hpf"},
        {"best_sequence": "ACGT", "best_score": 0.9, "objective_mode": "log_gap"},
    ])
    assert out["best_seed"]["best_score"] == pytest.approx(0.9)
