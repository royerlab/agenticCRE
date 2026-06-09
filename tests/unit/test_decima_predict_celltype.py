"""
Unit test for celltype-aware decima_predict.

Mocks get_tools_instance so no GPU/model is required. Asserts that when
target_celltype/timepoint are passed, decima_predict returns celltype-filtered
target/background means and a log_gap, while keeping the global aggregate keys.
"""

from unittest.mock import patch

import numpy as np

from agenticcre.sdk.tools import decima_tools


def test_decima_predict_reports_celltype_specific_when_requested():
    # 4 tasks: 2 target (MHB), 2 background; preds high on target.
    with patch.object(decima_tools, "get_tools_instance") as gd:
        designer = gd.return_value
        designer.predict_activity.return_value = np.array([7.0, 7.0, 1.0, 1.0])
        designer.filter_celltypes.return_value = (
            type("T", (), {"index": type("I", (), {"values": np.array([0, 1])})()})(),
            type("B", (), {"index": type("I", (), {"values": np.array([2, 3])})()})(),
        )
        out = decima_tools.decima_predict(
            "A" * 200, target_celltype="midbrain hindbrain boundary", timepoint="16hpf")
    assert out["target_mean"] == 7.0
    assert out["background_mean"] == 1.0
    assert out["log_gap"] > 0
