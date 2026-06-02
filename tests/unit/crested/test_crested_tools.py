"""Unit tests for CREsted SDK tools (loader patched out)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np


def _fake_loader(classes):
    loader = MagicMock()
    loader.classes = list(classes)
    loader.seq_len = 2114
    loader.model_name = "DeepZebraFish"
    return loader


def test_crested_predict_returns_labelled_dict():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a", "b", "c"])
    loader.predict.return_value = np.array([[0.3, 0.1]])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_predict("ACGT", celltypes=["c", "a"])

    assert out["model"] == "crested"
    assert out["model_name"] == "DeepZebraFish"
    assert out["celltypes"] == ["c", "a"]
    assert out["seq_len"] == 2114
    assert out["predictions"] == [[0.3, 0.1]]
    loader.predict.assert_called_once_with("ACGT", celltypes=["c", "a"], batch_size=128)


def test_crested_list_celltypes_filters_by_contains():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["neuron_24hpf", "muscle_24hpf", "neuron_48hpf"])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_list_celltypes(contains="neuron")

    assert out["n_classes_total"] == 3
    names = [c["name"] for c in out["classes"]]
    assert names == ["neuron_24hpf", "neuron_48hpf"]
    assert out["classes"][0]["index"] == 0
    assert out["classes"][1]["index"] == 2


def test_crested_design_returns_dict():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a", "b"])
    loader.design.return_value = ["GGGGCCCC"]
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_design("b", n_sequences=1, n_mutations=5)

    assert out["model"] == "crested"
    assert out["target_celltype"] == "b"
    assert out["sequences"] == ["GGGGCCCC"]
    loader.design.assert_called_once_with(
        "b", n_sequences=1, n_mutations=5, objective="target", off_target_celltypes=None
    )


def test_handle_tool_call_dispatches_and_wraps_errors():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a"])
    loader.predict.return_value = np.array([[0.5]])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        ok = crested_tools.handle_tool_call("crested_predict", {"sequence": "ACGT"})
    assert ok["model"] == "crested"

    err = crested_tools.handle_tool_call("nope", {})
    assert "error" in err


def test_schemas_match_functions():
    from agenticcre.sdk.tools import crested_tools

    names = {s["name"] for s in crested_tools.CRESTED_TOOL_SCHEMAS}
    assert names == {"crested_predict", "crested_design", "crested_list_celltypes"}
    for schema in crested_tools.CRESTED_TOOL_SCHEMAS:
        assert "input_schema" in schema and "description" in schema


def test_crested_design_threads_and_echoes_objective():
    from unittest.mock import patch

    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a", "b"])
    loader.design.return_value = ["GGGG"]
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_design("b", objective="log_gap", off_target_celltypes=["a"])
    assert out["objective"] == "log_gap"
    _, kw = loader.design.call_args
    assert kw["objective"] == "log_gap"
    assert kw["off_target_celltypes"] == ["a"]


def test_crested_design_schema_has_objective():
    from agenticcre.sdk.tools import crested_tools

    sch = next(s for s in crested_tools.CRESTED_TOOL_SCHEMAS if s["name"] == "crested_design")
    props = sch["input_schema"]["properties"]
    assert props["objective"]["enum"] == ["target", "simple_gap", "log_gap"]
    assert "off_target_celltypes" in props
