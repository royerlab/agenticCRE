"""The real public MCP routes must reach the same enforced iteration ceiling."""
import json
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from tests.grelu_stub import ensure_grelu
ensure_grelu()

from agenticcre.tools.grelu_tools import GReLUTools
from agenticcre.mcp import mammalian_server, optimization_server, slurm_wrapper


@pytest.mark.asyncio
@pytest.mark.parametrize("entrypoint,model", [
    (optimization_server.grelu_optimize_mcp, "mpra-gosai"),
    (mammalian_server.mammalian_optimize_mcp, "mpra-gosai"),
    (optimization_server.optimize_sequence_mcp, "grelu-mpra-gosai"),
])
@pytest.mark.parametrize("cap,requested,expected", [("1", 100, 1), ("5", 2, 2), ("0", 10, 0), (None, 3, 3)])
async def test_public_route_enforces_ceiling_at_executed_optimizer(
    entrypoint, model, cap, requested, expected, monkeypatch, tmp_path
):
    monkeypatch.setenv("AGENTICCRE_EXECUTION_MODE", "direct")
    monkeypatch.setattr(slurm_wrapper, "_router", None)
    if cap is None:
        monkeypatch.delenv("AGENTICCRE_MAX_OPT_ITERS", raising=False)
    else:
        monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", cap)
    tools = GReLUTools(device="cpu")
    tools.config["seq_len"] = 4
    tools._tasks_df = pd.DataFrame({"name": ["target", "background"]})
    tools._model = MagicMock()
    tools._model.predict_on_seqs.return_value = np.array([[[5.], [1.]]])
    trajectory = pd.DataFrame([{"iter": 0, "seq": "AAAA", "prediction_score": 4.0}])
    with patch("agenticcre.sdk.tools.grelu_tools.get_grelu_tools_instance", return_value=tools), \
         patch("grelu.design.evolve", return_value=trajectory) as evolve, \
         patch("agenticcre.sdk.slurm_executor.SLURMToolExecutor.execute", side_effect=AssertionError("unexpected scheduler use")):
        response = await entrypoint.handler({"target_celltype": [0], "model": model,
                                             "start_sequence": "AAAA", "max_iterations": requested,
                                             "output_csv": str(tmp_path / "history.csv"), "verbose": False})
    result = json.loads(response["content"][0]["text"])
    assert "error" not in result, result
    assert evolve.call_args.kwargs["max_iter"] == expected
    assert result["num_iterations"] == 0  # Synthetic trajectory contains only the seed.
    assert result["max_iterations"] == expected


@pytest.mark.parametrize("cap,requested", [("-1", 10), (None, -1), ("invalid", 2)])
def test_invalid_budget_fails_before_model_load(cap, requested, monkeypatch):
    if cap is None:
        monkeypatch.delenv("AGENTICCRE_MAX_OPT_ITERS", raising=False)
    else:
        monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", cap)
    tools = GReLUTools(device="cpu")
    with patch.object(tools, "_load_model") as load:
        with pytest.raises(ValueError):
            tools.optimize_sequence([0], max_iterations=requested)
    load.assert_not_called()
