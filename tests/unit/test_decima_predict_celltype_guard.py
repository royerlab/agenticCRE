"""``decima_predict`` must refuse an unresolvable target, not return NaN.

``filter_celltypes`` matches ``(celltype, timepoint)`` by exact equality against
a sparse task panel. The Zebrahub checkpoint carries 304 heads over 154 labels
and 10 timepoints, so only 19.7% of label-timepoint combinations exist. Asking
for an absent pair is ordinary, not exotic: ``midbrain`` has a head at 19 hpf
only, and at 14 hpf the sole MHB-family label is
``midbrain hindbrain boundary neural keel``.

Every optimizer guards ``len(target_tasks) == 0`` and raises. ``decima_predict``
did not, and numpy makes that silent:

    predictions[empty].mean() = nan   (RuntimeWarning only)
    np.argmax([nan, 0.5, 0.2]) = 0    (the NaN wins)

So an agent naming an absent pair received a normal-looking dict with NaN in
``target_mean`` and ``log_gap``, and any downstream ranking over those values
selected the NaN. ``decima_predict`` is agent-facing, which is what makes this
worth a hard error.
"""
from __future__ import annotations

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

pytest.importorskip("torch")
# gReLU is conda-only and pulls a GPU stack, so it is not a dependency of this
# package. A module-level importorskip here hid this file from every CI run.
# The stand-in supplies the few pure helpers the code path reaches; a gReLu env
# still gets the real package.
ensure_grelu()

from agenticcre.sdk.tools import decima_tools  # noqa: E402


# ── the numpy behaviour this guard exists to prevent ──────────────────────

def test_empty_index_mean_is_a_silent_nan():
    """Documents why an empty task set cannot be allowed to reach the mean."""
    predictions = np.array([1.0, 2.0, 3.0, 4.0])
    with np.errstate(invalid="ignore"), pytest.warns(RuntimeWarning):
        value = predictions[np.array([], dtype=int)].mean()
    assert np.isnan(value)
    # and a NaN then wins any downstream selection
    assert int(np.argmax(np.array([np.nan, 0.5, 0.2]))) == 0


# ── the guard itself ──────────────────────────────────────────────────────

def _fake_tasks(index):
    """Stand-in for the DataFrames ``filter_celltypes`` returns.

    A real pandas frame, so ``.index.values`` behaves exactly as in production.
    An earlier version of this fixture used a bare ndarray, which made the tests
    fail on ``AttributeError`` rather than on the NaN they are meant to catch --
    a red for the wrong reason proves nothing.
    """
    import pandas as pd

    return pd.DataFrame({"cell_type": ["x"] * len(index)},
                        index=pd.Index(list(index), dtype=int))


class _FakeTools:
    """Returns an empty target set, as an absent (celltype, timepoint) does."""

    def __init__(self, n_tasks=6, target_index=()):
        self.n_tasks = n_tasks
        self._target_index = target_index
        self.minimal_promoter_seq = ""

    def filter_celltypes(self, target_celltype=None, timepoint=None):
        target = _fake_tasks(self._target_index)
        background = _fake_tasks([i for i in range(self.n_tasks)
                                  if i not in set(self._target_index)])
        return target, background

    def predict_activity(self, *a, **kw):
        return np.linspace(0.1, 1.0, self.n_tasks)


def _patch_tools(monkeypatch, tools):
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **kw: tools)


def test_absent_celltype_raises_instead_of_returning_nan(monkeypatch):
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    with pytest.raises(ValueError, match="No tasks found"):
        decima_tools.decima_predict(
            sequence="ACGT" * 50,
            target_celltype="midbrain",
            timepoint="14hpf",
        )


def test_the_error_names_the_pair_that_failed(monkeypatch):
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    with pytest.raises(ValueError) as exc:
        decima_tools.decima_predict(
            sequence="ACGT" * 50,
            target_celltype="midbrain",
            timepoint="14hpf",
        )
    message = str(exc.value)
    assert "midbrain" in message and "14hpf" in message


def test_a_resolvable_celltype_still_reports_finite_numbers(monkeypatch):
    _patch_tools(monkeypatch, _FakeTools(target_index=(0, 1)))
    result = decima_tools.decima_predict(
        sequence="ACGT" * 50,
        target_celltype="midbrain hindbrain boundary",
        timepoint="16hpf",
    )
    for key in ("target_mean", "background_mean", "log_gap"):
        assert key in result
        assert np.isfinite(result[key]), f"{key} was not finite"
    assert result["target_count"] == 2
    assert result["background_count"] == 4


def test_no_celltype_requested_skips_the_summary_entirely(monkeypatch):
    """Back-compatible: ``target_celltype=None`` must not start raising."""
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    result = decima_tools.decima_predict(sequence="ACGT" * 50)
    assert "target_mean" not in result
    assert "mean" in result
