import numpy as np
import pytest
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools


def _designer():
    # _compute_objective is pure (no model load); instantiate without __init__.
    return ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)


def test_target_only_scores_target_mean():
    d = _designer()
    preds = np.array([5.0, 5.0, 1.0, 1.0])
    score, t, b = d._compute_objective(preds, np.array([0, 1]), np.array([2, 3]),
                                       objective_mode="target_only")
    assert t == pytest.approx(5.0)
    assert score == pytest.approx(5.0)  # target_only ignores background


def test_unknown_objective_raises():
    d = _designer()
    preds = np.array([5.0, 1.0])
    with pytest.raises(ValueError, match="unknown objective_mode"):
        d._compute_objective(preds, np.array([0]), np.array([1]),
                             objective_mode="bogus_mode")
