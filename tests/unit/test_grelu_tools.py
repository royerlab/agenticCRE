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

# gReLU is a heavy, conda-only dependency (not in the pip [dev] extras). Skip
# this module when it is unavailable — e.g. in CI's plain-pip environment. It
# still runs in the gReLu conda env where grelu is installed.
pytest.importorskip("grelu")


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
        # The first nine columns and their order are what
        # ism_viewer._COLUMN_MAP reads; keep them pinned.
        expected = [
            "round", "position", "base", "specificity",
            "target_mean", "background_mean", "sequence",
            "time_elapsed", "converged",
        ]
        assert header[:len(expected)] == expected
        # target_mean / background_mean are whatever on_aggfunc / off_aggfunc
        # produced, so the CSV names the pair that made its numbers.
        assert header[len(expected):] == ["on_aggfunc", "off_aggfunc"]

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

    def test_borzoi_caps_evolve_batch_size(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """Borzoi (524 kb, needs_insertion_site) must cap evolve batch_size.

        Regression for the 2026-06-02 finding: evolve was called with the full
        batch_size (default 64), so its per-iteration batched forward pass on
        the 524 kb context allocated 32-64 GiB of VRAM and OOM-killed on all
        but a 141 GB h200.  For insertion-site models the evolve batch must be
        capped to a small value.
        """
        from agenticcre.tools.grelu_tools import GReLUTools
        csv_path = str(tmp_path / "traj.csv")
        captured = {}
        def fake_evolve(**kwargs):
            captured.update(kwargs)
            return mock_evolve_df
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=fake_evolve):
            tools = GReLUTools(model="borzoi", organism="human")
            start = "A" * tools.config["seq_len"]
            tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence=start,
                max_iterations=2,
                batch_size=64,
                output_csv=csv_path,
                verbose=False,
            )
        # Requested 64, but Borzoi must run a small evolve batch.
        assert captured["batch_size"] < 64
        assert captured["batch_size"] <= 4

    def test_non_insertion_site_model_keeps_full_evolve_batch_size(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """Non-Borzoi models (e.g. mpra-gosai, 200 bp) keep the requested batch."""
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
                batch_size=64,
                output_csv=csv_path,
                verbose=False,
            )
        assert captured["batch_size"] == 64

    def test_borzoi_eval_repredict_uses_small_batch(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """Post-evolve re-prediction must also chunk small for Borzoi.

        The 2026-06-02 re-verify showed the evolve cap alone is insufficient:
        the post-evolve re-prediction (eval batch 8) OOM'd on a 40 GB GPU with
        the evolve cache still resident.  The eval chunk must be capped to the
        Borzoi evolve batch size for insertion-site models.
        """
        from agenticcre.tools.grelu_tools import GReLUTools
        captured = {}
        orig = GReLUTools._predict_on_seqs_chunked
        def spy(self, seqs, batch_size=8):
            captured["batch_size"] = batch_size
            return orig(self, seqs, batch_size=batch_size)
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=lambda **k: mock_evolve_df), \
             patch.object(GReLUTools, "_predict_on_seqs_chunked", spy):
            tools = GReLUTools(model="borzoi", organism="human")
            tools.optimize_sequence(
                target_celltypes=[0, 1],
                off_target_celltypes=None,
                start_sequence="A" * tools.config["seq_len"],
                max_iterations=2,
                batch_size=64,
                output_csv=str(tmp_path / "t.csv"),
                verbose=False,
            )
        assert captured["batch_size"] <= 4

    def test_borzoi_frees_cuda_cache_before_repredict(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """Evolve's cached VRAM must be released before the re-prediction."""
        from agenticcre.tools.grelu_tools import GReLUTools
        calls = []
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=lambda **k: mock_evolve_df), \
             patch.object(GReLUTools, "_free_cuda", autospec=True,
                          side_effect=lambda self: calls.append(1)):
            tools = GReLUTools(model="borzoi", organism="human")
            tools.optimize_sequence(
                target_celltypes=[0, 1],
                off_target_celltypes=None,
                start_sequence="A" * tools.config["seq_len"],
                max_iterations=2,
                output_csv=str(tmp_path / "t.csv"),
                verbose=False,
            )
        assert calls, "optimize_sequence must free CUDA cache between evolve and re-predict"

    def test_free_cuda_is_safe_without_gpu(self, mock_model):
        """_free_cuda must be a no-op (not raise) when CUDA is unavailable."""
        from agenticcre.tools.grelu_tools import GReLUTools
        with patch("grelu.resources.load_model", return_value=mock_model):
            tools = GReLUTools(model="mpra-gosai", organism="human")
        tools._free_cuda()  # must not raise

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
        # compare_func="subtract" for log_gap, and the default aggregation pair
        # must be mean-on / max-off.  gReLU resolves compare_func to a callable
        # and keeps no record of the name, so read the callable it resolved.
        # The previous assertion here was
        #     `... == "subtract" or hasattr(transform, "compare_func")`
        # whose second disjunct is always true, so it could not fail.
        from grelu.utils import get_aggfunc, get_compare_func
        transform = captured["prediction_transform"]
        assert transform.compare_func is get_compare_func("subtract", tensor=True)
        assert (transform.on_aggfunc, transform.off_aggfunc) == ("mean", "max")
        assert transform.on_transform.task_aggfunc is get_aggfunc("mean", tensor=True)
        assert transform.off_transform.task_aggfunc is get_aggfunc("max", tensor=True)

    def test_aggfuncs_are_forwarded_when_given(
        self, mock_model, mock_evolve_df, tmp_path
    ):
        """max/max must reach the transform; the default must stay mean/max."""
        from grelu.utils import get_aggfunc
        from agenticcre.tools.grelu_tools import GReLUTools
        captured = {}
        def fake_evolve(**kwargs):
            captured.update(kwargs)
            return mock_evolve_df
        with patch("grelu.resources.load_model", return_value=mock_model), \
             patch("grelu.design.evolve", side_effect=fake_evolve):
            tools = GReLUTools(model="mpra-gosai", organism="human")
            result = tools.optimize_sequence(
                target_celltypes=["HepG2"],
                off_target_celltypes=["K562"],
                start_sequence="A" * 200,
                max_iterations=2,
                output_csv=str(tmp_path / "traj.csv"),
                on_aggfunc="max",
                off_aggfunc="max",
                verbose=False,
            )
        transform = captured["prediction_transform"]
        assert (transform.on_aggfunc, transform.off_aggfunc) == ("max", "max")
        assert transform.on_transform.task_aggfunc is get_aggfunc("max", tensor=True)
        assert (result["on_aggfunc"], result["off_aggfunc"]) == ("max", "max")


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


class TestCudaAllocConf:
    """PYTORCH_CUDA_ALLOC_CONF default reduces VRAM fragmentation for Borzoi."""

    def test_ensure_cuda_alloc_conf_sets_default_when_absent(self, monkeypatch):
        from agenticcre.tools.grelu_tools import _ensure_cuda_alloc_conf
        monkeypatch.delenv("PYTORCH_CUDA_ALLOC_CONF", raising=False)
        _ensure_cuda_alloc_conf()
        assert "expandable_segments" in os.environ["PYTORCH_CUDA_ALLOC_CONF"]

    def test_ensure_cuda_alloc_conf_respects_existing(self, monkeypatch):
        from agenticcre.tools.grelu_tools import _ensure_cuda_alloc_conf
        monkeypatch.setenv("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:128")
        _ensure_cuda_alloc_conf()
        assert os.environ["PYTORCH_CUDA_ALLOC_CONF"] == "max_split_size_mb:128"
