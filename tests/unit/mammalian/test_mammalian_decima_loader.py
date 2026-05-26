"""Unit tests for the mammalian Decima HF loader."""

from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import pytest


def _install_fake_native_decima(monkeypatch: pytest.MonkeyPatch, lightning_model):
    fake_decima = types.ModuleType("decima")
    fake_model_pkg = types.ModuleType("decima.model")
    fake_lightning = types.ModuleType("decima.model.lightning")
    fake_lightning.LightningModel = lightning_model
    fake_model_pkg.lightning = fake_lightning
    fake_decima.model = fake_model_pkg
    monkeypatch.setitem(sys.modules, "decima", fake_decima)
    monkeypatch.setitem(sys.modules, "decima.model", fake_model_pkg)
    monkeypatch.setitem(sys.modules, "decima.model.lightning", fake_lightning)


def _install_fake_hf(monkeypatch: pytest.MonkeyPatch, hf_hub_download):
    fake_hf = types.ModuleType("huggingface_hub")
    fake_hf.hf_hub_download = hf_hub_download
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hf)


def test_loader_downloads_and_loads_checkpoint_with_native_decima(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    model = MagicMock()
    download_calls = []
    load_calls = []

    class FakeLightningModel:
        @staticmethod
        def load_from_checkpoint(path):
            load_calls.append(path)
            return model

    def fake_hf_hub_download(**kwargs):
        download_calls.append(kwargs)
        return "/tmp/rep0.ckpt"

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, fake_hf_hub_download)

    loader = MammalianDecimaLoader(device="cpu")
    loaded = loader.load()

    assert loaded is model
    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep0.ckpt"
    assert loader.checkpoint_path == "/tmp/rep0.ckpt"
    assert download_calls == [
        {
            "repo_id": "Genentech/decima-model",
            "filename": "rep0.ckpt",
            "revision": None,
            "cache_dir": None,
            "token": None,
            "local_files_only": False,
        }
    ]
    assert load_calls == ["/tmp/rep0.ckpt"]
    model.to.assert_called_once_with("cpu")
    model.eval.assert_called_once_with()


def test_loader_supports_inline_repo_filename(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")

    loader = MammalianDecimaLoader(checkpoint="Genentech/decima-model::rep2.ckpt")

    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep2.ckpt"


def test_loader_supports_safetensor_files(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    model = MagicMock()
    safetensor_calls = []

    class FakeLightningModel:
        @staticmethod
        def load_safetensor(path):
            safetensor_calls.append(path)
            return model

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, lambda **kwargs: "/tmp/rep0.safetensors")

    loader = MammalianDecimaLoader(filename="rep0.safetensors", device=0)
    loaded = loader.load()

    assert loaded is model
    assert safetensor_calls == ["/tmp/rep0.safetensors"]
    model.to.assert_called_once_with("cuda:0")
    model.eval.assert_called_once_with()


def test_loader_passes_hf_download_options(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles.mammalian_decima import MammalianDecimaLoader

    model = MagicMock()
    calls = []

    class FakeLightningModel:
        @staticmethod
        def load_from_checkpoint(path):
            return model

    def fake_hf_hub_download(**kwargs):
        calls.append(kwargs)
        return "/cache/rep1.ckpt"

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, fake_hf_hub_download)

    MammalianDecimaLoader(
        filename="rep1.ckpt",
        revision="main",
        cache_dir="/cache/hf",
        token="token123",
        local_files_only=True,
    ).load()

    assert calls[0]["filename"] == "rep1.ckpt"
    assert calls[0]["revision"] == "main"
    assert calls[0]["cache_dir"] == "/cache/hf"
    assert calls[0]["token"] == "token123"
    assert calls[0]["local_files_only"] is True


def test_loader_fails_fast_outside_decima_env(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")

    with pytest.raises(DecimaEnvUnavailable, match="gReLu-decima-hf"):
        MammalianDecimaLoader().load()


def test_loader_wraps_download_failure_with_env_remediation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    class FakeLightningModel:
        @staticmethod
        def load_from_checkpoint(path):  # pragma: no cover - should not be reached
            return MagicMock()

    def fake_hf_hub_download(**kwargs):
        raise RuntimeError("repo not found")

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, fake_hf_hub_download)

    with pytest.raises(DecimaEnvUnavailable) as excinfo:
        MammalianDecimaLoader().load()

    message = str(excinfo.value)
    assert "download" in message
    assert "gReLu-decima-hf" in message
    assert "Genentech/decima-model" in message
    assert "rep0.ckpt" in message
    assert "repo not found" in message


def test_loader_wraps_checkpoint_load_failure_with_env_remediation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    class FakeLightningModel:
        @staticmethod
        def load_from_checkpoint(path):
            raise RuntimeError("bad checkpoint")

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, lambda **kwargs: "/tmp/rep0.ckpt")

    with pytest.raises(DecimaEnvUnavailable) as excinfo:
        MammalianDecimaLoader().load()

    assert "load" in str(excinfo.value)
    assert "bad checkpoint" in str(excinfo.value)


def test_loader_rejects_mouse() -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    with pytest.raises(ValueError, match="mouse Decima"):
        MammalianDecimaLoader(organism="mouse")


def test_predict_falls_back_when_predict_on_seqs_lacks_celltypes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    class FakeModel:
        def to(self, device):
            return self

        def eval(self):
            return self

        def predict_on_seqs(self, seqs):
            return {"seqs": seqs, "shape": [1, 3, 10]}

    class FakeLightningModel:
        @staticmethod
        def load_from_checkpoint(path):
            return FakeModel()

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu-decima-hf")
    _install_fake_native_decima(monkeypatch, FakeLightningModel)
    _install_fake_hf(monkeypatch, lambda **kwargs: "/tmp/rep0.ckpt")

    result = MammalianDecimaLoader(device="cpu").predict("A" * 200, celltypes=["K562"])

    assert result["predictions"] == {
        "seqs": ["A" * 200],
        "shape": [1, 3, 10],
    }
    assert result["celltypes_requested"] == ["K562"]
    assert "unfiltered" in result["note"]
