"""Narrow safe-unpickling coverage for gReLU Lightning checkpoints."""
from __future__ import annotations

import pickle
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from agenticcre.tools.grelu_tools import _grelu_checkpoint_safe_globals


def _write_marker(path: str) -> None:
    Path(path).write_text("executed")


class _ExecutablePayload:
    def __init__(self, marker: Path):
        self.marker = marker

    def __reduce__(self):
        return _write_marker, (str(self.marker),)


def test_scoped_numpy_globals_load_checkpoint_metadata_weights_only(tmp_path):
    checkpoint = tmp_path / "numpy-metadata.ckpt"
    expected = np.array([1.25, -2.5], dtype=np.float32)
    torch.save({"epoch": 1, "numpy_metadata": expected}, checkpoint)

    with _grelu_checkpoint_safe_globals(torch):
        loaded = torch.load(checkpoint, map_location="cpu", weights_only=True)

    np.testing.assert_array_equal(loaded["numpy_metadata"], expected)
    assert loaded["epoch"] == 1


def test_unknown_executable_global_stays_rejected_and_context_is_restored(tmp_path):
    checkpoint = tmp_path / "unknown-global.ckpt"
    marker = tmp_path / "must-not-exist"
    torch.save({"payload": _ExecutablePayload(marker)}, checkpoint)
    before = list(torch.serialization.get_safe_globals())

    with pytest.raises(pickle.UnpicklingError, match="Unsupported global"):
        with _grelu_checkpoint_safe_globals(torch):
            torch.load(checkpoint, map_location="cpu", weights_only=True)

    assert not marker.exists()
    assert torch.serialization.get_safe_globals() == before


def test_torch_without_safe_globals_keeps_legacy_loader_behavior():
    torch_module = SimpleNamespace(serialization=SimpleNamespace(safe_globals=None))
    marker = []

    with _grelu_checkpoint_safe_globals(torch_module):
        marker.append("entered")

    assert marker == ["entered"]
