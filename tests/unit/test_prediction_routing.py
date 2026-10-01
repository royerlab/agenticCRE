"""Run real MCP handlers through the router without loading model weights."""

import json
from unittest.mock import Mock

import pytest

from agenticcre.mcp import mammalian_server, prediction_server, slurm_wrapper
from agenticcre.sdk.execution import ExecutionMode, ExecutionRouter
from agenticcre.sdk.environment import NodeType
from agenticcre.sdk.tools.registry import ToolRegistry


CASES = [
    (prediction_server.decima_predict_mcp, {}, "decima_predict", prediction_server, "_get_decima"),
    (prediction_server.grelu_predict_mcp, {}, "grelu_predict", prediction_server, "_get_grelu"),
    (prediction_server.predict_activity_mcp, {"model": "daniodecima"}, "decima_predict", prediction_server, "_get_decima"),
    (prediction_server.predict_activity_mcp, {"model": "grelu-borzoi"}, "grelu_predict", prediction_server, "_get_grelu"),
    (mammalian_server.mammalian_predict_mcp, {"model": "borzoi"}, "mammalian_predict", mammalian_server, "_get_mammalian"),
    (mammalian_server.mammalian_predict_mcp, {"model": "decima", "device": "cuda"}, "mammalian_predict", mammalian_server, "_get_mammalian"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("handler,extra,tool_name,module,getter", CASES)
@pytest.mark.parametrize("mode,node,offload", [
    (ExecutionMode.AUTO, NodeType.LOGIN, True),
    (ExecutionMode.AUTO, NodeType.COMPUTE, False),
    (ExecutionMode.SLURM, NodeType.COMPUTE, True),
    (ExecutionMode.DIRECT, NodeType.LOGIN, False),
])
async def test_prediction_routes_without_running_weights(monkeypatch, tmp_path, handler, extra, tool_name,
                                                         module, getter, mode, node, offload):
    monkeypatch.setattr("agenticcre.sdk.execution.detect_node_type", lambda: node)
    monkeypatch.setattr("agenticcre.sdk.execution.is_slurm_available", lambda: True)
    monkeypatch.setattr("agenticcre.sdk.execution.should_use_slurm", lambda: node is NodeType.LOGIN)
    router = ExecutionRouter(mode=mode, output_dir=tmp_path)
    executor = Mock()
    executor.execute.return_value = {"route": "scheduler"}
    router._slurm_executor = executor
    monkeypatch.setattr(slurm_wrapper, "_router", router)
    model = Mock()
    getattr(model, tool_name).return_value = {"route": "direct"}
    model._normalise_model.side_effect = lambda value: value
    monkeypatch.setattr(module, getter, lambda: model)
    result = await handler.handler({"sequence": "ACGT", **extra})
    payload = json.loads(result["content"][0]["text"])
    assert payload["route"] == ("scheduler" if offload else "direct")
    if offload:
        assert executor.execute.call_args.kwargs["tool_name"] == tool_name
        getattr(model, tool_name).assert_not_called()
        if extra.get("model") == "grelu-borzoi":
            assert executor.execute.call_args.kwargs["tool_input"]["model"] == "borzoi"
    else:
        executor.execute.assert_not_called()
        getattr(model, tool_name).assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("model", ["decima", "human-decima"])
async def test_deliberate_human_decima_cpu_bypasses_scheduler(monkeypatch, model):
    module = Mock()
    module._normalise_model.return_value = "decima"
    module.mammalian_predict.return_value = {"device": "cpu"}
    monkeypatch.setattr(mammalian_server, "_get_mammalian", lambda: module)
    monkeypatch.setattr(slurm_wrapper, "get_router", Mock(side_effect=AssertionError("CPU used scheduler")))
    result = await mammalian_server.mammalian_predict_mcp.handler({"sequence": "ACGT", "model": model})
    assert json.loads(result["content"][0]["text"])["device"] == "cpu"


def test_fresh_registry_can_execute_mammalian_scheduler_payload(monkeypatch):
    from agenticcre.sdk.tools import mammalian_tools

    predictor = Mock(return_value={"prediction": 1})
    monkeypatch.setitem(mammalian_tools.TOOL_FUNCTIONS, "mammalian_predict", predictor)
    registry = ToolRegistry()
    registry.register_all_tools()
    assert registry.handle_tool_call("mammalian_predict", {"sequence": "ACGT"}) == {"prediction": 1}
    predictor.assert_called_once_with(sequence="ACGT")
