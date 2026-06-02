"""Unit tests for the CREsted (DeepZebraFish) oracle loader.

Fully mocked: a fake ``crested`` module is injected into sys.modules so these
tests need no crested env, no Keras, and no GPU.
"""
from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import numpy as np
import pytest


def _install_fake_crested(monkeypatch, *, classes, preds=None, design_ret=None):
    """Inject a fake `crested` package exposing the API the loader calls."""
    fake = types.ModuleType("crested")
    fake_tl = types.ModuleType("crested.tl")
    fake_utils = types.ModuleType("crested.utils")

    keras_model = MagicMock()
    keras_model.input_shape = (None, 2114, 4)
    keras_model.output_shape = (None, len(classes))

    fake.get_model = MagicMock(return_value=("/fake/DeepZebraFish.keras", list(classes)))
    fake_utils.load_model = MagicMock(return_value=keras_model)
    fake_tl.predict = MagicMock(
        return_value=preds if preds is not None else np.zeros((1, len(classes)))
    )
    fake_tl.contribution_scores = MagicMock(return_value=np.zeros((1, 2114, 4)))

    # CREsted 1.8.1: the canonical ISE entry point is crested.tl.design.in_silico_evolution
    # (crested.tl.enhancer_design_in_silico_evolution is the deprecated alias).
    fake_tl_design = types.ModuleType("crested.tl.design")
    fake_tl_design.in_silico_evolution = MagicMock(
        return_value=design_ret if design_ret is not None else ["ACGT"]
    )
    fake_tl_design.EnhancerOptimizer = MagicMock(name="EnhancerOptimizer")
    fake_tl.design = fake_tl_design

    fake.tl = fake_tl
    fake.utils = fake_utils
    monkeypatch.setitem(sys.modules, "crested", fake)
    monkeypatch.setitem(sys.modules, "crested.tl", fake_tl)
    monkeypatch.setitem(sys.modules, "crested.tl.design", fake_tl_design)
    monkeypatch.setitem(sys.modules, "crested.utils", fake_utils)
    return fake, keras_model


def test_env_guard_raises_outside_crested_env(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader, CREstedEnvUnavailable

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")
    with pytest.raises(CREstedEnvUnavailable):
        CREstedLoader().load()


def test_load_fetches_model_and_caches_classes_and_seqlen(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["hatching_gland_24hpf", "neuron_48hpf", "muscle_24hpf"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, keras_model = _install_fake_crested(monkeypatch, classes=classes)

    loader = CREstedLoader()
    model = loader.load()

    assert model is keras_model
    fake.get_model.assert_called_once_with("DeepZebraFish")
    assert loader.classes == classes
    assert loader.seq_len == 2114
    # load() is idempotent / cached
    loader.load()
    fake.get_model.assert_called_once()


def test_class_index_resolves_name_and_passes_int_through(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    _install_fake_crested(monkeypatch, classes=classes)

    loader = CREstedLoader()
    loader.load()
    assert loader.class_index("b") == 1
    assert loader.class_index(2) == 2
    with pytest.raises(ValueError):
        loader.class_index("not_a_class")


def test_predict_filters_to_requested_celltypes(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    preds = np.array([[0.1, 0.2, 0.3]])
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=classes, preds=preds)

    loader = CREstedLoader()
    full = loader.predict("ACGT")
    np.testing.assert_allclose(full, preds)

    sel = loader.predict("ACGT", celltypes=["c", "a"])
    np.testing.assert_allclose(sel, np.array([[0.3, 0.1]]))
    # predict passes the sequence as a list to crested.tl.predict
    args, kwargs = fake.tl.predict.call_args
    assert kwargs["input"] == ["ACGT"] or args[0] == ["ACGT"]


def test_design_resolves_target_index(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=classes, design_ret=["GGGG"])

    loader = CREstedLoader()
    out = loader.design("b", n_sequences=2, n_mutations=5)
    assert out == ["GGGG"]
    _, kwargs = fake.tl.design.in_silico_evolution.call_args
    assert kwargs["target"] == 1
    assert kwargs["n_sequences"] == 2
    assert kwargs["n_mutations"] == 5


def test_design_simple_gap_passes_optimizer_and_default_offidx(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=["a", "b", "c"])
    CREstedLoader().design("b", objective="simple_gap")
    _, kw = fake.tl.design.in_silico_evolution.call_args
    assert "enhancer_optimizer" in kw
    assert kw["off_target_idx"] is None
    fake.tl.design.EnhancerOptimizer.assert_called_once()


def test_design_off_target_celltypes_resolved_to_indices(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=["a", "b", "c"])
    CREstedLoader().design("b", objective="log_gap", off_target_celltypes=["a", "c"])
    _, kw = fake.tl.design.in_silico_evolution.call_args
    assert kw["off_target_idx"] == [0, 2]


def test_design_unknown_objective_raises(monkeypatch):
    import pytest

    from agenticcre.oracles.crested import CREstedLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    _install_fake_crested(monkeypatch, classes=["a", "b", "c"])
    with pytest.raises(ValueError):
        CREstedLoader().design("b", objective="bogus")


def test_design_target_objective_unchanged(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=["a", "b", "c"])
    CREstedLoader().design("b")  # default objective="target"
    _, kw = fake.tl.design.in_silico_evolution.call_args
    assert "enhancer_optimizer" not in kw
    assert "off_target_idx" not in kw
