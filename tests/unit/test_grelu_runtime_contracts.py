"""CPU/device forwarding and truthful executed-round accounting without weights."""
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
import torch
from tests.grelu_stub import ensure_grelu, is_stub
ensure_grelu()

from agenticcre.sdk.tools import grelu_tools as sdk
from agenticcre.sdk.tools import mammalian_tools as mammalian
from agenticcre.tools.grelu_tools import GReLUTools


class ToyModel:
    def __init__(self):
        self.data_params = {"tasks": {"name": ["target", "background"]}, "train": {"seq_len": 4}}
        self.transform = None
        self.devices = []

    def eval(self):
        return self

    def get_task_idxs(self, tasks, invert=False):
        indices = [0, 1] if tasks is None else [int(t) for t in tasks]
        return [i for i in (0, 1) if i not in indices] if invert else indices

    def add_transform(self, transform):
        self.transform = transform

    def reset_transform(self):
        self.transform = None

    def predict_on_seqs(self, sequences, device="cpu"):
        self.devices.append(device)
        # Exercise the same device move the actual loader/inference uses.
        torch.zeros(1).to(device)
        y = np.asarray([[[1 + s.count("A")], [1.]] for s in sequences], dtype=np.float32)
        return self.transform.compute(y) if self.transform is not None else y

    def predict_on_dataset(self, dataset, **kwargs):
        from grelu.sequence.format import convert_input_type
        seqs = convert_input_type(torch.stack([dataset[i] for i in range(len(dataset))]), "strings")
        return self.predict_on_seqs(seqs, device=kwargs.get("devices", "cpu"))


@pytest.fixture(autouse=True)
def clear_cache():
    sdk.reset_grelu_tools_instances()
    yield
    sdk.reset_grelu_tools_instances()


def toy_tools(device="cpu"):
    tools = GReLUTools(device=device)
    tools._model = ToyModel()
    tools._tasks_df = pd.DataFrame(tools._model.data_params["tasks"])
    tools.config["seq_len"] = 4
    return tools


def test_cpu_default_and_device_specific_cache(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    cpu = sdk.get_grelu_tools_instance()
    assert cpu.device == "cpu"
    assert cpu is sdk.get_grelu_tools_instance(device="cpu")
    gpu = sdk.get_grelu_tools_instance(device=0)
    assert gpu is sdk.get_grelu_tools_instance(device="cuda:0")
    assert gpu is sdk.get_grelu_tools_instance(device="cuda")
    assert gpu is not cpu
    assert sdk.get_grelu_tools_instance(device=1) is not gpu
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    assert sdk.get_grelu_tools_instance() is gpu
    assert sdk.get_grelu_tools_instance(device="cpu") is cpu
    assert GReLUTools().device == 0


@pytest.mark.parametrize("device", [-1, True, "cuda:-1", "tpu", "0"])
def test_bad_device_rejected_before_loading(device):
    with pytest.raises(ValueError, match="device must"):
        sdk.get_grelu_tools_instance(device=device)


@pytest.mark.parametrize("interface", [sdk, mammalian])
def test_explicit_cpu_prediction_and_metadata_without_cuda(monkeypatch, interface):
    def forbidden(*args, **kwargs):
        raise AssertionError("Explicit CPU must not probe or initialize CUDA")
    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    monkeypatch.setattr(torch.cuda, "_lazy_init", forbidden)
    tools = toy_tools()
    sdk._tools_instances[("mpra-gosai", "human", "cpu")] = tools
    prefix = "grelu" if interface is sdk else "mammalian"
    result = getattr(interface, prefix + "_predict")("AAAA", model="mpra-gosai", device="cpu")
    listing = getattr(interface, prefix + "_list_celltypes")(model="mpra-gosai", device="cpu")
    assert result["total_tracks"] == listing["total_tracks"] == 2
    assert tools._model.devices == ["cpu"]


@pytest.mark.skipif(is_stub(), reason="requires installed gReLU evolve")
@pytest.mark.parametrize("start,budget,executed", [("AAAA", 2, 1), ("CCCC", 2, 2), ("AAAA", 0, 0)])
def test_real_evolve_reports_executed_rounds(start, budget, executed, tmp_path):
    tools = toy_tools()
    result = tools.optimize_sequence([0], start_sequence=start, element_length=4,
        max_iterations=budget, output_csv=str(tmp_path / "trajectory.csv"), verbose=False, num_workers=0)
    trajectory = pd.read_csv(result["output_csv"])
    assert result["num_iterations"] == executed == trajectory["round"].max()
    assert result["max_iterations"] == result["requested_max_iterations"] == budget
    assert result["best_sequence"].count("A") == max(s.count("A") for s in trajectory["sequence"])


@pytest.mark.asyncio
async def test_mcp_scheduler_preserves_device_and_defers_auto_resolution(monkeypatch):
    from agenticcre.mcp import prediction_server, mammalian_server
    calls = []
    async def record(name, payload, **kwargs):
        calls.append((name, dict(payload)))
        return {"ok": True}
    monkeypatch.setattr(prediction_server, "execute_with_slurm", record)
    monkeypatch.setattr(mammalian_server, "execute_with_slurm", record)
    for entrypoint in [prediction_server.grelu_predict_mcp, mammalian_server.mammalian_predict_mcp]:
        await entrypoint.handler({"sequence": "AAAA", "device": "cpu"})
        assert calls[-1][1]["device"] == "cpu"
        await entrypoint.handler({"sequence": "AAAA"})
        assert "device" not in calls[-1][1]
    payload, _ = mammalian_server._mammalian_to_grelu_optimize_payload(
        {"target_celltype": [0], "model": "mpra-gosai", "device": "cpu"})
    assert payload["device"] == "cpu"


@pytest.mark.parametrize("interface", [sdk, mammalian])
def test_public_optimization_honors_cpu_and_reports_budget(interface, tmp_path):
    tools = toy_tools()
    sdk._tools_instances[("mpra-gosai", "human", "cpu")] = tools
    trajectory = pd.DataFrame([{"iter": 0, "seq": "AAAA", "prediction_score": 4.}])
    prefix = "grelu" if interface is sdk else "mammalian"
    with patch("grelu.design.evolve", return_value=trajectory) as evolve:
        result = getattr(interface, prefix + "_optimize")([0], model="mpra-gosai",
            start_sequence="AAAA", max_iterations=2, device="cpu", verbose=False,
            output_csv=str(tmp_path / "trajectory.csv"))
    assert evolve.call_args.kwargs["devices"] == "cpu"
    assert result["num_iterations"] == 0
    assert result["max_iterations"] == 2


def test_capped_budget_is_distinct_from_requested_and_executed(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", "1")
    trajectory = pd.DataFrame([{"iter": 0, "seq": "AAAA", "prediction_score": 4.}])
    with patch("grelu.design.evolve", return_value=trajectory):
        result = toy_tools().optimize_sequence([0], start_sequence="AAAA", max_iterations=10,
            verbose=False, output_csv=str(tmp_path / "trajectory.csv"))
    assert result["requested_max_iterations"] == 10
    assert result["max_iterations"] == 1
    assert result["num_iterations"] == 0


#: gReLU SDK tools that run a model and therefore must advertise a device.
#: grelu_list_models reads the registry alone, loads no weights, and takes no
#: device. Named here so that adding a tool without a device fails this test
#: until the new tool is classified.
GRELU_TOOLS_WITHOUT_DEVICE = {"grelu_list_models"}


def test_sdk_and_mcp_device_schemas_expose_cpu_and_gpu_indices():
    from agenticcre.mcp import prediction_server, mammalian_server
    for schema in sdk.GRELU_TOOL_SCHEMAS:
        if schema["name"] in GRELU_TOOLS_WITHOUT_DEVICE:
            assert "device" not in schema["input_schema"]["properties"]
            continue
        assert schema["input_schema"]["properties"]["device"]["type"] == ["string", "integer"]
    for schema in mammalian.MAMMALIAN_TOOL_SCHEMAS:
        if schema["name"] != "mammalian_known_cres":
            assert schema["input_schema"]["properties"]["device"]["type"] == ["string", "integer"]
    for tool in [prediction_server.grelu_predict_mcp, prediction_server.grelu_list_celltypes_mcp,
                 mammalian_server.mammalian_predict_mcp, mammalian_server.mammalian_optimize_mcp,
                 mammalian_server.mammalian_list_celltypes_mcp]:
        assert tool.input_schema["properties"]["device"]["type"] == ["string", "integer"]


def test_cpu_public_loader_passes_device_to_model_loading(monkeypatch):
    import grelu.resources
    model = ToyModel()
    def load_model(**kwargs):
        assert kwargs["device"] == "cpu"
        torch.zeros(1).to(kwargs["device"])
        return model
    monkeypatch.setattr(grelu.resources, "load_model", load_model)
    monkeypatch.setattr(torch.cuda, "_lazy_init", lambda: pytest.fail("CPU initialized CUDA"))
    result = sdk.grelu_predict("AAAA", device="cpu")
    assert result["total_tracks"] == 2
    assert sdk.grelu_list_celltypes(device="cpu")["total_tracks"] == 2


@pytest.mark.asyncio
async def test_generic_prediction_and_metadata_aliases_honor_device(monkeypatch):
    from agenticcre.mcp import prediction_server
    tools = toy_tools()
    sdk._tools_instances[("mpra-gosai", "human", "cpu")] = tools
    async def direct(name, payload, direct_handler):
        return direct_handler(name, payload)
    monkeypatch.setattr(prediction_server, "execute_with_slurm", direct)
    await prediction_server.predict_activity_mcp.handler(
        {"sequence": "AAAA", "model": "grelu-mpra-gosai", "device": "cpu"})
    for tool in [prediction_server.filter_celltypes_mcp, prediction_server.list_celltypes_mcp]:
        await tool.handler({"model": "grelu-mpra-gosai", "device": "cpu"})
        assert "device" in tool.input_schema["properties"]
    assert tools._model.devices == ["cpu"]
