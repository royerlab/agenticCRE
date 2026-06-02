"""Unit tests for CREsted ISE specificity objectives (pure numpy, no GPU/crested)."""
from __future__ import annotations

import numpy as np
import pytest

from agenticcre.oracles.crested_objectives import OPTIMIZERS, log_gap, simple_gap

# 3 mutants x 4 classes; target = class 0.
# mutant 0: target highest (10) but off also high  -> small gap (target-only would pick this)
# mutant 1: target 8, off low                       -> largest gap (the SPECIFIC winner)
# mutant 2: low everywhere
PREDS = np.array(
    [
        [10.0, 9.0, 9.0, 9.0],
        [8.0, 1.0, 1.0, 1.0],
        [2.0, 1.0, 1.0, 1.0],
    ]
)


def test_naive_target_argmax_picks_mutant0():
    assert int(np.argmax(PREDS[:, 0])) == 0  # the non-specific choice


def test_simple_gap_picks_specific_mutant():
    assert simple_gap(PREDS, None, 0) == 1


def test_log_gap_picks_specific_mutant():
    assert log_gap(PREDS, None, 0) == 1


def test_default_off_is_all_other_excluding_target():
    T = PREDS[:, 0]
    B = PREDS[:, [1, 2, 3]].mean(axis=1)
    assert simple_gap(PREDS, None, 0) == int(np.argmax(T - B))


def test_explicit_off_target_idx():
    assert simple_gap(PREDS, None, 0, off_target_idx=[1]) == 1


def test_multi_target_averages_target_columns():
    idx = simple_gap(PREDS, None, [0, 1])
    T = PREDS[:, [0, 1]].mean(axis=1)
    B = PREDS[:, [2, 3]].mean(axis=1)
    assert idx == int(np.argmax(T - B))


def test_log_gap_handles_zeros_without_error():
    z = np.array([[0.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]])
    assert log_gap(z, None, 0) == 1


def test_empty_off_raises():
    one_col = np.array([[1.0], [2.0]])
    with pytest.raises(ValueError):
        simple_gap(one_col, None, 0)  # only the target column exists -> no off-targets


def test_optimizers_registry():
    assert set(OPTIMIZERS) == {"simple_gap", "log_gap"}


def test_explicit_off_always_excludes_target():
    # Spec section 3: the target column(s) are ALWAYS dropped from the off set,
    # even when an explicit off_target_idx is given (no double-counting).
    from agenticcre.oracles.crested_objectives import _resolve_indices

    tgt, off = _resolve_indices(4, 0, [0, 1, 2])
    assert tgt == [0]
    assert off == [1, 2]  # target 0 removed from the explicit off list

    tgt2, off2 = _resolve_indices(4, [0, 1], [0, 1, 2, 3])
    assert tgt2 == [0, 1]
    assert off2 == [2, 3]


def test_explicit_off_equal_to_target_raises():
    from agenticcre.oracles.crested_objectives import _resolve_indices

    with pytest.raises(ValueError):
        _resolve_indices(4, 0, [0])  # only the target -> empty off after exclusion
