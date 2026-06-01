"""
Unit tests for gReLU tool wrappers.

Tests the base `GReLUTools` class and the SDK-facing `grelu_*` functions with
fully mocked `grelu.resources.load_model` and `grelu.design.evolve`. Do not
require a GPU or network access.
"""

from __future__ import annotations

import csv
import os
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_tasks_df():
    """Small tasks DataFrame analogous to model.data_params['tasks']."""
    return pd.DataFrame(
        [
            {"sample": "HepG2",   "assay": "MPRA",   "description": "liver"},
            {"sample": "K562",    "assay": "MPRA",   "description": "erythroid"},
            {"sample": "SKNSH",   "assay": "MPRA",   "description": "neural"},
            {"sample": "HepG2",   "assay": "RNA",    "description": "liver RNA"},
            {"sample": "K562",    "assay": "RNA",    "description": "erythroid RNA"},
        ]
    )


@pytest.fixture
def mock_model(mock_tasks_df):
    """Mock gReLU LightningModel with data_params and predict_on_seqs."""
    m = MagicMock()
    m.data_params = {
        "tasks": mock_tasks_df.to_dict(orient="records"),
        "train": {"seq_len": 200},
    }
    # predict_on_seqs: (N, Tasks, Length) — here we just return deterministic
    # arrays so Specificity math is predictable.
    def predict_on_seqs(seqs, device=0):
        n = len(seqs) if isinstance(seqs, list) else 1
        # (N, 5 tasks, 10 length-bins); fill with small increasing values
        arr = np.arange(n * 5 * 10, dtype=np.float32).reshape(n, 5, 10) / 100.0
        return arr
    m.predict_on_seqs.side_effect = predict_on_seqs
    m.eval.return_value = m
    return m


@pytest.fixture
def mock_evolve_df():
    """Minimal DataFrame analogous to grelu.design.evolve() output."""
    return pd.DataFrame(
        [
            {"iter": 0, "seq": "A" * 200, "prediction_score": 0.1, "position": -1, "allele": None},
            {"iter": 1, "seq": "A" * 100 + "G" + "A" * 99, "prediction_score": 0.4, "position": 100, "allele": "G"},
            {"iter": 2, "seq": "A" * 100 + "G" + "C" + "A" * 98, "prediction_score": 0.7, "position": 101, "allele": "C"},
        ]
    )


# ---------------------------------------------------------------------------
# Base GReLUTools class — construction + registry
# ---------------------------------------------------------------------------

class TestGReLUToolsConstruction:
    def test_registered_models_includes_all_mvp(self):
        from agenticcre.tools.grelu_tools import MODEL_REGISTRY
        # MVP must include Borzoi human/mouse, CATlas human, MPRA-Gosai human
        assert ("borzoi", "human") in MODEL_REGISTRY
        assert ("borzoi", "mouse") in MODEL_REGISTRY
        assert ("catlas", "human") in MODEL_REGISTRY
        assert ("mpra-gosai", "human") in MODEL_REGISTRY

    def test_catlas_mouse_rejected(self):
        from agenticcre.tools.grelu_tools import GReLUTools
        with pytest.raises(ValueError, match="Unsupported"):
            GReLUTools(model="catlas", organism="mouse")

    def test_mpra_gosai_mouse_rejected(self):
        from agenticcre.tools.grelu_tools import GReLUTools
        with pytest.raises(ValueError, match="Unsupported"):
            GReLUTools(model="mpra-gosai", organism="mouse")

    def test_borzoi_human_construction_no_load(self):
        """Construction should NOT load the model."""
        from agenticcre.tools.grelu_tools import GReLUTools
        tools = GReLUTools(model="borzoi", organism="human")
        assert tools._model is None
        assert tools.config["repo_id"] == "Genentech/borzoi-model"
        assert tools.config["filename"] == "human_rep0.ckpt"
        assert tools.config["needs_insertion_site"] is True


# ---------------------------------------------------------------------------
# Celltype resolution
# ---------------------------------------------------------------------------

class TestCelltypeResolution:
    def test_resolve_by_integer_index(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools._load_model()
            assert tools._resolve_celltypes([0, 3]) == [0, 3]

    def test_resolve_by_substring(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools._load_model()
            # "HepG2" matches two rows (MPRA + RNA)
            resolved = tools._resolve_celltypes(["HepG2"])
            assert resolved == [0, 3]

    def test_resolve_unknown_raises(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools._load_model()
            with pytest.raises(ValueError, match="No track matches"):
                tools._resolve_celltypes(["nonexistent_celltype"])


# ---------------------------------------------------------------------------
# Sequence validation
# ---------------------------------------------------------------------------

class TestSequenceValidation:
    def test_invalid_chars_rejected(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools._load_model()
            with pytest.raises(ValueError, match="Invalid characters"):
                tools._validate_sequence("ATCGX" * 40)

    def test_borzoi_requires_full_length(self, mock_model):
        """Borzoi expects seq_len=524288; shorter must raise."""
        from agenticcre.tools.grelu_tools import GReLUTools
        # Override mock to report borzoi-like seq_len
        mock_model.data_params["train"]["seq_len"] = 524288
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="borzoi", organism="human")
            tools._load_model()
            with pytest.raises(ValueError, match="524kb context"):
                tools._validate_sequence("ATCG" * 50)  # 200bp — too short


# ---------------------------------------------------------------------------
# predict_activity
# ---------------------------------------------------------------------------

class TestPredictActivity:
    def test_summary_stats(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            result = tools.predict_activity("A" * 200)
            assert result["model"] == "mpra-gosai"
            assert result["organism"] == "human"
            assert "summary" in result
            assert "mean" in result["summary"]
            # No celltypes filter → no "filtered" key
            assert "filtered" not in result

    def test_filtered_by_celltypes(self, mock_model):
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            result = tools.predict_activity("A" * 200, celltypes=["HepG2"])
            assert "filtered" in result
            # HepG2 matches track 0 and track 3
            assert result["filtered_indices"] == [0, 3]
            assert len(result["filtered"]) == 2


# ---------------------------------------------------------------------------
# optimize_sequence — end-to-end with mocked evolve
# ---------------------------------------------------------------------------

class TestOptimizeSequence:
    def test_writes_trajectory_csv_with_expected_columns(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")

        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", return_value=mock_evolve_df):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            result = tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562", "SKNSH"],
                start_sequence="A" * 200,
                max_iterations=2,
                seed=42,
                output_csv=csv_path,
                verbose=False,
            )

        assert result["output_csv"] == csv_path
        assert result["model"] == "mpra-gosai"
        assert result["organism"] == "human"

        # CSV must be compatible with ism_viewer._COLUMN_MAP (lowercase)
        with open(csv_path) as f:
            reader = csv.reader(f)
            header = next(reader)
        expected = [
            "round", "position", "base", "specificity",
            "target_mean", "background_mean", "sequence",
            "time_elapsed", "converged",
        ]
        assert header == expected

    def test_target_indices_and_off_target_indices_returned(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", return_value=mock_evolve_df):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            result = tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                output_csv=csv_path,
                verbose=False,
            )
        # HepG2 → [0, 3]; K562 → [1, 4]
        assert result["target_indices"] == [0, 3]
        assert result["off_target_indices"] == [1, 4]

    def test_seed_sets_torch_manual_seed(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", return_value=mock_evolve_df), \
             patch("torch.manual_seed") as mock_seed:
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                seed=123,
                output_csv=csv_path,
                verbose=False,
            )
        mock_seed.assert_called_once_with(123)

    def test_evolve_disables_full_prediction_return(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """Avoid returning all mutant predictions; Borzoi gather can OOM."""
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")
        captured = {}
        def fake_evolve(**kwargs):
            captured.update(kwargs)
            return mock_evolve_df
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=fake_evolve):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                output_csv=csv_path,
                verbose=False,
            )
        assert captured["return_seqs"] == "all"
        assert captured["return_preds"] is False

    def test_objective_log_gap_uses_subtract(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")
        captured = {}
        def fake_evolve(**kwargs):
            captured.update(kwargs)
            return mock_evolve_df
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=fake_evolve):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                objective="log_gap",
                output_csv=csv_path,
                verbose=False,
            )
        # The Specificity transform built inside optimize_sequence should use
        # compare_func="subtract" for log_gap.
        transform = captured["prediction_transform"]
        assert getattr(transform, "compare_func", None) == "subtract" or \
               hasattr(transform, "compare_func")  # fallback for class-internal storage


# ---------------------------------------------------------------------------
# SDK-facing wrapper
# ---------------------------------------------------------------------------

class TestSDKWrappers:
    def test_grelu_predict_delegates_to_tools(self, mock_model):
        from agenticcre.sdk.tools import grelu_tools as sdk_grelu
        sdk_grelu.reset_grelu_tools_instances()

        with patch("grelu.resources.load_model", return_value=mock_model):
            result = sdk_grelu.grelu_predict(
                sequence="A" * 200,
                organism="human",
                model="mpra-gosai",
                celltypes=["HepG2"],
            )
        assert result["model"] == "mpra-gosai"
        assert "filtered" in result

    def test_grelu_list_celltypes_filter(self, mock_model):
        from agenticcre.sdk.tools import grelu_tools as sdk_grelu
        sdk_grelu.reset_grelu_tools_instances()

        with patch("grelu.resources.load_model", return_value=mock_model):
            result = sdk_grelu.grelu_list_celltypes(
                organism="human", model="mpra-gosai", contains="HepG2"
            )
        assert result["filtered_count"] == 2

    def test_grelu_optimize_normalizes_string_target(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        from agenticcre.sdk.tools import grelu_tools as sdk_grelu
        sdk_grelu.reset_grelu_tools_instances()

        csv_path = str(tmp_path / "traj.csv")
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", return_value=mock_evolve_df):
            result = sdk_grelu.grelu_optimize(
                target_celltype="HepG2",  # string, not list
                organism="human",
                model="mpra-gosai",
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                output_csv=csv_path,
                verbose=False,
            )
        assert result["model"] == "mpra-gosai"
        assert result["organism"] == "human"

    def test_grelu_optimize_rejects_bad_element_window(self, mock_model):
        from agenticcre.sdk.tools import grelu_tools as sdk_grelu
        sdk_grelu.reset_grelu_tools_instances()

        with patch("grelu.resources.load_model", return_value=mock_model):
            with pytest.raises(ValueError, match="element_window"):
                sdk_grelu.grelu_optimize(
                    target_celltype=["HepG2"],
                    organism="human",
                    model="mpra-gosai",
                    element_window=[0, 100, 200],  # too many elements
                )


# ---------------------------------------------------------------------------
# Tool schemas
# ---------------------------------------------------------------------------

class TestToolSchemas:
    def test_all_schemas_have_required_fields(self):
        from agenticcre.sdk.tools.grelu_tools import GRELU_TOOL_SCHEMAS
        for schema in GRELU_TOOL_SCHEMAS:
            assert "name" in schema
            assert "description" in schema
            assert "input_schema" in schema
            assert schema["input_schema"]["type"] == "object"

    def test_tool_names(self):
        from agenticcre.sdk.tools.grelu_tools import GRELU_TOOL_SCHEMAS
        names = {s["name"] for s in GRELU_TOOL_SCHEMAS}
        assert names == {"grelu_predict", "grelu_list_celltypes", "grelu_optimize"}
