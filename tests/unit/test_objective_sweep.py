import numpy as np
import pytest
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools


def _designer():
    # _compute_objective is pure (no model load); instantiate without __init__.
    return ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)


def test_target_only_scores_target_mean():
    d = _designer()
    preds = np.array([5.0, 5.0, 1.0, 1.0])
    score, t, b = d._compute_objective(preds, np.array([0, 1]), np.array([2, 3]),
                                       objective_mode="target_only")
    assert t == pytest.approx(5.0)
    assert score == pytest.approx(5.0)  # target_only ignores background


def test_simple_objective_uses_target_minus_mean_background():
    d = _designer()
    preds = np.array([4.0, 2.0, 1.0, 3.0])

    score, target_mean, background_mean = d._compute_objective(
        preds, np.array([0, 1]), np.array([2, 3]), objective_mode="simple"
    )

    assert target_mean == pytest.approx(3.0)
    assert background_mean == pytest.approx(2.0)
    assert score == pytest.approx(1.0)


def test_log_gap_uses_natural_log_and_default_epsilon_point_one():
    d = _designer()
    preds = np.array([2.0, 0.5])

    score, _, _ = d._compute_objective(
        preds, np.array([0]), np.array([1]), objective_mode="log_gap"
    )

    assert score == pytest.approx(np.log(2.0 + 0.1) - np.log(0.5 + 0.1))


@pytest.mark.parametrize("mode", ["hybrid_ratio", "hybrid_weighted_ratio"])
def test_hybrid_ratio_aliases_use_requested_epsilon(mode):
    d = _designer()
    preds = np.array([3.0, 1.0])

    score, _, _ = d._compute_objective(
        preds, np.array([0]), np.array([1]), objective_mode=mode, ratio_epsilon=0.25
    )

    assert score == pytest.approx(3.0 / 1.25)

def test_unknown_objective_raises():
    d = _designer()
    preds = np.array([5.0, 1.0])
    with pytest.raises(ValueError, match="unknown objective_mode"):
        d._compute_objective(preds, np.array([0]), np.array([1]),
                             objective_mode="bogus_mode")


import asyncio
import json
from unittest.mock import patch, AsyncMock
from agenticcre.mcp import optimization_server as opt


@pytest.mark.asyncio
async def test_decima_optimize_seeds_fans_out_per_seed_objective():
    captured = []

    async def fake_exec(tool_name, args):
        captured.append(dict(args)); return {"ok": True}

    seeds = [
        {"start_sequence": "A" * 200, "objective_mode": "log_gap"},
        {"start_sequence": "A" * 200, "objective_mode": "simple"},
        {"start_sequence": "A" * 200, "objective_mode": "target_only"},
    ]
    with patch.object(opt, "execute_with_slurm", side_effect=fake_exec):
        # @tool wraps the async fn in an SdkMcpTool whose .handler is callable.
        sub = await opt.decima_optimize_seeds_mcp.handler({
            "target_celltype": "midbrain hindbrain boundary",
            "seeds": seeds, "objective_mode": "log_gap",
        })
        # The handler fires background asyncio tasks and returns immediately;
        # await them deterministically so this test isn't order/loop-dependent.
        run_id = json.loads(sub["content"][0]["text"])["run_id"]
        await asyncio.gather(*opt._pending_seed_tasks.get(run_id, []))
    objs = sorted(a["objective_mode"] for a in captured)
    assert objs == ["log_gap", "simple", "target_only"]   # per-seed override wins
    assert len(captured) == 3


@pytest.fixture(autouse=True)
def _pin_zebrahub_checkpoint(monkeypatch):
    """Pin the CONFIGURED checkpoint so a stage default exists at all.

    These tests need A checkpoint, not a particular one. Without one,
    `default_stage()` returns None and every call below raises
    StageCheckpointUndeterminedError, which is the PR #436 guard working
    correctly on a request that never said which checkpoint it meant. CI
    configures no checkpoint, so this file passed only on a machine that
    happened to have one. Zebrahub is the vocabulary this file's stage
    literals are written in.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
