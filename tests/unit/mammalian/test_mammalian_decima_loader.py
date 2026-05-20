"""Unit tests for the mammalian Decima HF loader."""

from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import pytest


def _install_fake_grelu(monkeypatch: pytest.MonkeyPatch, load_model):
    fake_grelu = types.ModuleType("grelu")
    fake_resources = types.ModuleType("grelu.resources")
    fake_resources.load_model = load_model
    fake_grelu.resources = fake_resources
    monkeypatch.setitem(sys.modules, "grelu", fake_grelu)
    monkeypatch.setitem(sys.modules, "grelu.resources", fake_resources)
    return fake_resources


def test_loader_calls_grelu_load_model_with_repo_filename_and_device(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    model = MagicMock()
    calls = []

    def fake_load_model(**kwargs):
        calls.append(kwargs)
        return model

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_grelu(monkeypatch, fake_load_model)

    loader = MammalianDecimaLoader(device="cpu")
    loaded = loader.load()

    assert loaded is model
    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep0.ckpt"
    assert calls == [
        {
            "repo_id": "Genentech/decima-model",
            "filename": "rep0.ckpt",
            "device": "cpu",
        }
    ]
    model.eval.assert_called_once_with()


def test_loader_supports_inline_repo_filename(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_grelu(monkeypatch, lambda **kwargs: MagicMock())

    loader = MammalianDecimaLoader(checkpoint="Genentech/decima-model::rep2.ckpt")

    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep2.ckpt"


def test_loader_fails_fast_outside_decima_env(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")

    with pytest.raises(DecimaEnvUnavailable, match="gReLu-decima-hf"):
        MammalianDecimaLoader().load()


def test_loader_wraps_load_model_failure_with_env_remediation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    def fake_load_model(**kwargs):
        raise RuntimeError("checkpoint not found")

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_grelu(monkeypatch, fake_load_model)

    with pytest.raises(DecimaEnvUnavailable) as excinfo:
        MammalianDecimaLoader().load()

    message = str(excinfo.value)
    assert "gReLu-decima-hf" in message
    assert "Genentech/decima-model" in message
    assert "rep0.ckpt" in message
    assert "checkpoint not found" in message


def test_loader_rejects_mouse() -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    with pytest.raises(ValueError, match="human"):
        MammalianDecimaLoader(organism="mouse")


def test_predict_falls_back_when_predict_on_seqs_lacks_celltypes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    class FakeModel:
        def eval(self):
            return self

        def predict_on_seqs(self, seqs, device="cpu"):
            return {"seqs": seqs, "device": device, "shape": [1, 3, 10]}

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_grelu(monkeypatch, lambda **kwargs: FakeModel())

    result = MammalianDecimaLoader(device="cpu").predict("A" * 200, celltypes=["K562"])

    assert result["predictions"] == {
        "seqs": ["A" * 200],
        "device": "cpu",
        "shape": [1, 3, 10],
    }
    assert result["celltypes_requested"] == ["K562"]
    assert "unfiltered" in result["note"]
