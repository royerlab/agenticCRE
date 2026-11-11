"""Tests for the key tables and helpers that the model dispatcher tools share.

The tables list the keys that only one backend takes. They are checked here
against the real function signatures, so a table cannot drift from the code.
"""

import inspect

import pytest

from agenticcre.mcp.dispatch_args import (
    OPTIMIZATION_KEYS,
    PREDICTION_KEYS,
    drop_other_backend_args,
    report_ignored_args,
)
from agenticcre.sdk.tools import decima_tools as dt
from agenticcre.sdk.tools import grelu_tools as gt

TABLES = [OPTIMIZATION_KEYS, PREDICTION_KEYS]
TABLE_IDS = ["optimization", "prediction"]


def _parameters(*functions):
    """The parameter names that any of the functions takes."""
    return {name for fn in functions for name in inspect.signature(fn).parameters}


DECIMA_PREDICTION = _parameters(
    dt.decima_predict, dt.decima_filter_tasks, dt.decima_list_celltypes,
)
GRELU_PREDICTION = _parameters(gt.grelu_predict, gt.grelu_list_celltypes)


@pytest.mark.parametrize("table", TABLES, ids=TABLE_IDS)
def test_a_key_belongs_to_one_backend_only(table):
    assert not (table.decima_only & table.grelu_only)


def test_optimization_table_drops_nothing_that_its_backend_takes():
    assert not (OPTIMIZATION_KEYS.decima_only & _parameters(gt.grelu_optimize))
    assert not (OPTIMIZATION_KEYS.grelu_only & _parameters(dt.decima_optimize))


def test_prediction_table_drops_nothing_that_its_backend_takes():
    assert not (PREDICTION_KEYS.decima_only & GRELU_PREDICTION)
    assert not (PREDICTION_KEYS.grelu_only & DECIMA_PREDICTION)


def test_prediction_table_names_every_key_that_only_one_backend_takes():
    """``model`` is the dispatcher key. The dispatcher maps it and never drops it."""
    assert DECIMA_PREDICTION - GRELU_PREDICTION <= PREDICTION_KEYS.decima_only
    assert GRELU_PREDICTION - DECIMA_PREDICTION - {"model"} <= PREDICTION_KEYS.grelu_only


def test_target_celltype_is_shared_by_the_optimizers_only():
    """The one key that the two tables classify differently."""
    assert "target_celltype" in _parameters(dt.decima_optimize, gt.grelu_optimize)
    assert "target_celltype" not in GRELU_PREDICTION
    assert "target_celltype" not in OPTIMIZATION_KEYS.decima_only
    assert "target_celltype" in PREDICTION_KEYS.decima_only


def test_drop_removes_the_foreign_keys_in_place_and_returns_them_sorted():
    payload = {"seed": 1, "organism": "human", "target_celltype": "t", "timepoint": "x"}

    dropped = drop_other_backend_args("decima", payload, OPTIMIZATION_KEYS)

    assert dropped == ["organism"]
    assert payload == {"seed": 1, "target_celltype": "t", "timepoint": "x"}


@pytest.mark.parametrize("model", ["grelu-catlas", "no-such-model"])
def test_every_model_except_decima_loses_the_decima_only_keys(model):
    """An unknown model name takes the gReLU branch here. The caller rejects it later."""
    payload = {"timepoint": "x", "seed": 1}

    assert drop_other_backend_args(model, payload, OPTIMIZATION_KEYS) == ["timepoint"]
    assert payload == {"seed": 1}


def test_drop_leaves_a_key_that_belongs_to_neither_backend():
    payload = {"bogus_key": 1}

    assert drop_other_backend_args("decima", payload, PREDICTION_KEYS) == []
    assert payload == {"bogus_key": 1}


def test_report_names_the_dropped_keys_and_the_model():
    result = report_ignored_args({"ok": True}, ["seed"], "daniodecima")

    assert result["ok"] is True
    assert result["ignored_args"] == ["seed"]
    assert "daniodecima" in result["ignored_args_reason"]


def test_report_leaves_the_result_alone_when_nothing_was_dropped():
    assert report_ignored_args({"ok": True}, [], "decima") == {"ok": True}


def test_report_leaves_a_result_that_is_not_a_dict():
    assert report_ignored_args("plain text", ["seed"], "decima") == "plain text"
