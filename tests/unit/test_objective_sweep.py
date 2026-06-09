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


def test_decima_optimize_seeds_fans_out_per_seed_objective():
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
        out = asyncio.get_event_loop().run_until_complete(
            opt.decima_optimize_seeds_mcp.handler({
                "target_celltype": "midbrain hindbrain boundary",
                "seeds": seeds, "objective_mode": "log_gap",
            })
        )
    objs = sorted(a["objective_mode"] for a in captured)
    assert objs == ["log_gap", "simple", "target_only"]   # per-seed override wins
    assert len(captured) == 3
