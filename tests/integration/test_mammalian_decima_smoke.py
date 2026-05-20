"""Optional full smoke test for the mammalian Decima HF loader.

Runs only when TEST_MODE=full and the active conda env is gReLu-decima-hf.
"""

from __future__ import annotations

import os

import pytest


@pytest.mark.skipif(os.environ.get("TEST_MODE") != "full", reason="requires TEST_MODE=full")
@pytest.mark.skipif(
    os.environ.get("CONDA_DEFAULT_ENV") != "gReLu-decima-hf",
    reason="requires gReLu-decima-hf env",
)
def test_mammalian_decima_loader_real_hf_smoke() -> None:
    from agenticcre.oracles import MammalianDecimaLoader

    loader = MammalianDecimaLoader(device="cpu")
    model = loader.load()

    assert model is not None
    assert loader.repo_id == "Genentech/decima-model"
    assert loader.checkpoint_filename == "rep0.ckpt"
