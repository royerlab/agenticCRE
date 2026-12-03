"""Objective names, signed-output domains, and score provenance stay consistent."""
import csv
import time
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from tests.grelu_stub import ensure_grelu, is_stub
ensure_grelu()

from agenticcre.tools.grelu_tools import GReLUTools


def run_objective(tmp_path, predictions, objective="difference"):
    """Evaluate the real selected transform on tiny native-output tensors.

    CI's constructor-only gReLU stand-in exposes the same numpy comparison;
    a gReLU installation additionally exercises its real pooling transform.
    """
    predictions = np.asarray(predictions, dtype=np.float32)[..., None]
    sequences = ["AAAA", "CAAA"]
    tools = GReLUTools(device="cpu")
    tools.config["seq_len"] = 4
    tools._tasks_df = pd.DataFrame({"name": ["target", "background"]})
    oracle = MagicMock()
    oracle.predict_on_seqs.side_effect = lambda seqs, device: np.stack([
        predictions[sequences.index(seq)] for seq in seqs
    ])
    tools._model = oracle
    scores = []

    def evolve(**kwargs):
        transform = kwargs["prediction_transform"]
        if is_stub():
            value = transform.compare_func_numpy(predictions[:, :1], predictions[:, 1:])
        else:
            value = transform.compute(predictions)
        scores.extend(value.ravel().tolist())
        return pd.DataFrame([{"iter": i, "seq": seq, "prediction_score": score}
                             for i, (seq, score) in enumerate(zip(sequences, scores))])

    with patch("grelu.design.evolve", side_effect=evolve):
        result = tools.optimize_sequence([0], start_sequence="AAAA", max_iterations=1,
                                         objective=objective, verbose=False,
                                         output_csv=str(tmp_path / "trajectory.csv"))
    return result, scores


def test_difference_preserves_ranking_and_does_not_claim_to_be_log_ratio(tmp_path):
    result, scores = run_objective(tmp_path, [[10, 8], [2, .5]])
    assert scores == [2, 1.5]
    assert result["best_score"] == 2
    assert result["best_sequence"] == "AAAA"
    assert np.argmax(np.log([10, 2]) - np.log([8, .5])) == 1  # True log-ratio reverses it.
    assert result["objective"] == result["objective_requested"] == "difference"
    assert result["objective_formula"] == "T - B"
    assert result["prediction_scale"] == "native_model_output"
    assert result["objective_warning"] is None


def test_legacy_alias_preserves_scores_but_records_migration_in_result_and_csv(tmp_path):
    with pytest.warns(DeprecationWarning, match="deprecated alias"):
        result, scores = run_objective(tmp_path, [[10, 8], [2, .5]], objective="log_gap")
    assert scores == [2, 1.5]
    assert result["best_score"] == 2
    assert result["objective_requested"] == "log_gap"
    assert result["objective"] == "difference"
    assert "without taking logarithms" in result["objective_warning"]
    with open(result["output_csv"]) as handle:
        rows = list(csv.DictReader(handle))
    assert [float(row["specificity"]) for row in rows] == scores
    assert all(row["objective"] == "difference" and row["objective_requested"] == "log_gap"
               and row["objective_formula"] == "T - B"
               and row["prediction_scale"] == "native_model_output" for row in rows)


@pytest.mark.parametrize("predictions,expected", [
    ([[-2, -4], [0, -3]], [2, 3]),
    ([[0, 0], [-1, 0]], [0, -1]),
    ([[1e-10, 0], [0, -1e-10]], [1e-10, 1e-10]),
])
def test_signed_zero_and_near_zero_mpra_outputs_do_not_get_logged(tmp_path, predictions, expected):
    result, scores = run_objective(tmp_path, predictions)
    assert scores == pytest.approx(expected)
    assert np.isfinite(scores).all()
    assert np.isfinite(result["best_score"])


def test_existing_native_scale_division_is_not_silently_changed(tmp_path):
    result, scores = run_objective(tmp_path, [[-2, -4], [0, -3]], objective="fold_change")
    assert scores == [0.5, 0]
    assert result["objective"] == "fold_change"
    assert result["objective_formula"] == "T / B"
    assert result["prediction_scale"] == "native_model_output"


@pytest.mark.parametrize("comparison,target,background,expected", [
    ("subtract", [-2, 0, 3], [-4, 0, 0], [2, 0, 3]),
    ("divide", [1, -2], [1e-12, -4], [1e12, .5]),
])
def test_csv_fallback_agrees_with_native_objective(tmp_path, comparison, target, background, expected):
    path = tmp_path / "fallback.csv"
    tools = GReLUTools(device="cpu")
    tools._write_trajectory_csv(str(path), pd.DataFrame(), ["AAAA"] * len(target),
                                np.asarray(target), np.asarray(background), comparison,
                                time.time(), objective="difference" if comparison == "subtract" else "fold_change")
    with path.open() as handle:
        scores = [float(row["specificity"]) for row in csv.DictReader(handle)]
    assert scores == pytest.approx(expected)


def test_invalid_objective_fails_before_loading_weights():
    tools = GReLUTools(device="cpu")
    with patch.object(tools, "_load_model") as load:
        with pytest.raises(ValueError, match="objective must"):
            tools.optimize_sequence([0], objective="log_ratio")
    load.assert_not_called()


def test_public_schemas_name_backend_defaults_explicitly():
    from agenticcre.mcp.optimization_server import grelu_optimize_mcp, optimize_sequence_mcp
    from agenticcre.mcp.mammalian_server import mammalian_optimize_mcp
    for tool in (grelu_optimize_mcp, mammalian_optimize_mcp):
        schema = tool.input_schema["properties"]["objective"]
        assert schema["default"] == "difference"
        assert "difference" in schema["enum"] and "log_gap" in schema["enum"]
        assert "deprecated" in schema["description"]
    shared = optimize_sequence_mcp.input_schema["properties"]["objective"]
    assert "default" not in shared  # Defaults depend on the selected backend.
    assert "difference" in shared["enum"]
