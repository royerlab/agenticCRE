"""Unit tests for the per-method FastSeqProp hparam blocks in run_optimizer.py.

run_optimizer.py lives under analysis/ (not an importable package), so it is
loaded directly via importlib.util.spec_from_file_location. These tests exercise
ONLY the pure _fsp_hparams() function -- no GPU, no oracle, no grelu needed.
"""
import importlib.util
from pathlib import Path

import pytest

# --- load analysis/mhb-optimizer-benchmark/run_optimizer.py as a module --------
REPO = Path(__file__).resolve().parents[2]
RUN_OPTIMIZER_PY = REPO / "analysis" / "mhb-optimizer-benchmark" / "run_optimizer.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_optimizer_dive", RUN_OPTIMIZER_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


run_optimizer = _load_module()


# Exact frozen STE block (must NOT change -- matched seed42/MHB@16hpf/log_gap run).
FROZEN_STE = {
    "max_iterations": 500,
    "learning_rate": 0.01,
    "temperature": 1.0,
    "temperature_anneal": 0.995,
    "entropy_weight": 0.01,
    "eval_every": 10,
    "early_stopping_patience": 50,
    "logit_normalization": True,
    "use_gumbel": False,
}

# The 9 keys every block must expose.
EXPECTED_KEYS = {
    "max_iterations",
    "learning_rate",
    "temperature",
    "temperature_anneal",
    "entropy_weight",
    "eval_every",
    "early_stopping_patience",
    "logit_normalization",
    "use_gumbel",
}


def test_ste_hparams_frozen():
    """STE block with no overrides must equal the exact frozen dict."""
    got = run_optimizer._fsp_hparams("fastseqprop_ste", {})
    assert got == FROZEN_STE


def test_gumbel_has_own_block_and_flag():
    """Gumbel is a separate block: use_gumbel True and all 9 keys present."""
    got = run_optimizer._fsp_hparams("fastseqprop_gumbel", {})
    assert got["use_gumbel"] is True
    assert set(got.keys()) == EXPECTED_KEYS


def test_overrides_apply():
    """Allowed overrides are reflected in the returned dict."""
    overrides = {
        "learning_rate": 0.1,
        "temperature": 2.0,
        "temperature_anneal": 0.99,
        "max_iterations": 1000,
    }
    got = run_optimizer._fsp_hparams("fastseqprop_ste", overrides)
    assert got["learning_rate"] == 0.1
    assert got["temperature"] == 2.0
    assert got["temperature_anneal"] == 0.99
    assert got["max_iterations"] == 1000


def test_unknown_override_rejected():
    """An unknown override key raises ValueError."""
    with pytest.raises(ValueError):
        run_optimizer._fsp_hparams("fastseqprop_ste", {"bogus": 1})
