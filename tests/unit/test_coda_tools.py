"""
Unit tests for CODA/Malinois tool wrappers.

Tests cover:
- coda_predict: Activity prediction across K562, HepG2, SKNSH
- coda_list_celltypes: Listing available cell types
- coda_optimize: Sequence optimization for cell type specificity
- Tool registry integration
- Schema validation

All tests run with mocked model to enable fast testing without GPU.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from tests.config import (
    TestConfig,
    get_test_config,
    GPU_TOOLS,
    CPU_TOOLS,
)
from tests.conftest import (
    MockToolRegistry,
    load_fixture,
)


class TestCODAToolsClassification:
    """Tests for CODA tools in test configuration."""

    @pytest.mark.unit
    def test_coda_predict_is_gpu_tool(self):
        """coda_predict requires GPU and should be in GPU_TOOLS."""
        assert "coda_predict" in GPU_TOOLS

    @pytest.mark.unit
    def test_coda_optimize_is_gpu_tool(self):
        """coda_optimize requires GPU and should be in GPU_TOOLS."""
        assert "coda_optimize" in GPU_TOOLS

    @pytest.mark.unit
    def test_coda_list_celltypes_is_cpu_tool(self):
        """coda_list_celltypes is CPU-only and should be in CPU_TOOLS."""
        assert "coda_list_celltypes" in CPU_TOOLS

    @pytest.mark.unit
    def test_config_should_mock_coda_gpu_tools(self):
        """TestConfig correctly identifies CODA GPU tools for mocking."""
        config = TestConfig(mock_gpu_tools=True, mock_cpu_tools=False)

        assert config.should_mock_tool("coda_predict") is True
        assert config.should_mock_tool("coda_optimize") is True
        assert config.should_mock_tool("coda_list_celltypes") is False


class TestCODAToolSchemas:
    """Tests for CODA tool schema definitions."""

    @pytest.mark.unit
    def test_coda_tool_schemas_exist(self):
        """CODA tool schemas are properly defined."""
        from agenticcre.sdk.tools.coda_tools import CODA_TOOL_SCHEMAS

        assert len(CODA_TOOL_SCHEMAS) >= 3  # At least predict, list, optimize

        # Check schema names
        schema_names = {s["name"] for s in CODA_TOOL_SCHEMAS}
        assert "coda_predict" in schema_names
        assert "coda_list_celltypes" in schema_names
        assert "coda_optimize" in schema_names

    @pytest.mark.unit
    def test_coda_predict_schema_structure(self):
        """coda_predict schema has correct structure."""
        from agenticcre.sdk.tools.coda_tools import CODA_TOOL_SCHEMAS

        predict_schema = next(s for s in CODA_TOOL_SCHEMAS if s["name"] == "coda_predict")

        assert "description" in predict_schema
        assert "input_schema" in predict_schema
        assert predict_schema["input_schema"]["type"] == "object"
        assert "sequence" in predict_schema["input_schema"]["properties"]
        assert "sequence" in predict_schema["input_schema"]["required"]

    @pytest.mark.unit
    def test_coda_optimize_schema_structure(self):
        """coda_optimize schema has correct structure."""
        from agenticcre.sdk.tools.coda_tools import CODA_TOOL_SCHEMAS

        optimize_schema = next(s for s in CODA_TOOL_SCHEMAS if s["name"] == "coda_optimize")

        assert "description" in optimize_schema
        assert "input_schema" in optimize_schema
        props = optimize_schema["input_schema"]["properties"]

        assert "target_celltype" in props
        assert "start_sequence" in props
        assert "n_steps" in props
        assert props["target_celltype"]["enum"] == ["K562", "HepG2", "SKNSH"]
        assert "target_celltype" in optimize_schema["input_schema"]["required"]

    @pytest.mark.unit
    def test_coda_list_celltypes_schema_structure(self):
        """coda_list_celltypes schema has correct structure."""
        from agenticcre.sdk.tools.coda_tools import CODA_TOOL_SCHEMAS

        list_schema = next(s for s in CODA_TOOL_SCHEMAS if s["name"] == "coda_list_celltypes")

        assert "description" in list_schema
        assert "input_schema" in list_schema
        # Should have no required parameters
        assert list_schema["input_schema"].get("required", []) == []


class TestCODAToolDispatcher:
    """Tests for CODA tool dispatcher."""

    @pytest.mark.unit
    def test_tool_functions_dict_exists(self):
        """TOOL_FUNCTIONS dict is properly defined."""
        from agenticcre.sdk.tools.coda_tools import TOOL_FUNCTIONS

        assert "coda_predict" in TOOL_FUNCTIONS
        assert "coda_list_celltypes" in TOOL_FUNCTIONS
        assert "coda_optimize" in TOOL_FUNCTIONS

    @pytest.mark.unit
    def test_handle_tool_call_unknown_tool(self):
        """handle_tool_call returns error for unknown tools."""
        from agenticcre.sdk.tools.coda_tools import handle_tool_call

        result = handle_tool_call("nonexistent_tool", {})

        assert "error" in result
        assert "Unknown tool" in result["error"]

    @pytest.mark.unit
    def test_get_tool_schemas_returns_list(self):
        """get_tool_schemas returns list of schemas."""
        from agenticcre.sdk.tools.coda_tools import get_tool_schemas

        schemas = get_tool_schemas()

        assert isinstance(schemas, list)
        assert len(schemas) >= 3

    @pytest.mark.unit
    def test_get_available_tool_names(self):
        """get_available_tool_names returns expected names."""
        from agenticcre.sdk.tools.coda_tools import get_available_tool_names

        names = get_available_tool_names()

        assert "coda_predict" in names
        assert "coda_list_celltypes" in names
        assert "coda_optimize" in names


class TestCODAToolsWithMockRegistry:
    """Tests using MockToolRegistry for CODA tools."""

    @pytest.mark.unit
    def test_mock_coda_predict(self):
        """MockToolRegistry can mock coda_predict."""
        mock_response = {
            "K562": 2.45,
            "HepG2": 0.82,
            "SKNSH": 0.34,
            "mean": 1.20,
            "max": 2.45,
            "min": 0.34,
            "specificity": 1.87,
            "most_active_celltype": "K562"
        }

        registry = MockToolRegistry({"coda_predict": mock_response})
        result = registry.handle_tool_call("coda_predict", {"sequence": "ATCG" * 50})

        assert result["K562"] == 2.45
        assert result["HepG2"] == 0.82
        assert result["most_active_celltype"] == "K562"
        registry.assert_called("coda_predict", times=1)

    @pytest.mark.unit
    def test_mock_coda_list_celltypes(self):
        """MockToolRegistry can mock coda_list_celltypes."""
        mock_response = {
            "celltypes": ["K562", "HepG2", "SKNSH"],
            "count": 3,
            "model": "Malinois (CODA)",
            "species": "human"
        }

        registry = MockToolRegistry({"coda_list_celltypes": mock_response})
        result = registry.handle_tool_call("coda_list_celltypes", {})

        assert result["celltypes"] == ["K562", "HepG2", "SKNSH"]
        assert result["count"] == 3
        assert result["species"] == "human"

    @pytest.mark.unit
    def test_mock_coda_optimize(self):
        """MockToolRegistry can mock coda_optimize."""
        mock_response = {
            "best_sequence": "ATCG" * 50,
            "best_score": -1.85,
            "target_celltype": "HepG2",
            "target_activity": 3.25,
            "off_target_max": 0.92,
            "specificity_gap": 2.33,
            "num_steps": 100
        }

        registry = MockToolRegistry({"coda_optimize": mock_response})
        result = registry.handle_tool_call(
            "coda_optimize",
            {"target_celltype": "HepG2", "n_steps": 100}
        )

        assert result["target_celltype"] == "HepG2"
        assert result["specificity_gap"] == 2.33
        assert len(result["best_sequence"]) == 200


class TestCODAToolsFixtures:
    """Tests using fixture files for CODA tools."""

    @pytest.fixture
    def fixtures_dir(self):
        """Get fixtures directory."""
        return Path(__file__).parent.parent / "fixtures" / "tool_responses"

    @pytest.mark.unit
    def test_coda_predict_fixture_exists(self, fixtures_dir):
        """coda_predict fixture file exists and is valid JSON."""
        fixture_path = fixtures_dir / "coda_predict" / "default.json"
        assert fixture_path.exists(), f"Missing fixture: {fixture_path}"

        data = load_fixture(fixture_path)
        assert "K562" in data
        assert "HepG2" in data
        assert "SKNSH" in data
        assert "mean" in data

    @pytest.mark.unit
    def test_coda_optimize_fixture_exists(self, fixtures_dir):
        """coda_optimize fixture file exists and is valid JSON."""
        fixture_path = fixtures_dir / "coda_optimize" / "default.json"
        assert fixture_path.exists(), f"Missing fixture: {fixture_path}"

        data = load_fixture(fixture_path)
        assert "best_sequence" in data
        assert "target_celltype" in data
        assert "specificity_gap" in data

    @pytest.mark.unit
    def test_coda_list_celltypes_fixture_exists(self, fixtures_dir):
        """coda_list_celltypes fixture file exists and is valid JSON."""
        fixture_path = fixtures_dir / "coda_list_celltypes" / "default.json"
        assert fixture_path.exists(), f"Missing fixture: {fixture_path}"

        data = load_fixture(fixture_path)
        assert "celltypes" in data
        assert len(data["celltypes"]) == 3
        assert "K562" in data["celltypes"]


class TestCODAToolsRegistry:
    """Tests for CODA tools registration in global registry."""

    @pytest.mark.unit
    def test_coda_tools_registered(self):
        """CODA tools are registered in global registry."""
        from agenticcre.sdk.tools.registry import get_registry, reset_registry

        # Reset to ensure fresh registration
        reset_registry()
        registry = get_registry()

        # Check tools are registered
        assert "coda_predict" in registry
        assert "coda_list_celltypes" in registry
        assert "coda_optimize" in registry

    @pytest.mark.unit
    def test_coda_tools_in_available_tools(self):
        """CODA tools appear in available tools list."""
        from agenticcre.sdk.tools.registry import get_available_tools, reset_registry

        reset_registry()
        available = get_available_tools()

        assert "coda_predict" in available
        assert "coda_list_celltypes" in available
        assert "coda_optimize" in available

    @pytest.mark.unit
    def test_coda_tools_schemas_in_all_schemas(self):
        """CODA tool schemas appear in all schemas."""
        from agenticcre.sdk.tools.registry import get_all_tool_schemas, reset_registry

        reset_registry()
        schemas = get_all_tool_schemas()
        schema_names = {s["name"] for s in schemas}

        assert "coda_predict" in schema_names
        assert "coda_list_celltypes" in schema_names
        assert "coda_optimize" in schema_names

    @pytest.mark.unit
    def test_coda_tools_module_grouping(self):
        """CODA tools are grouped under 'coda' module."""
        from agenticcre.sdk.tools.registry import get_registry, reset_registry

        reset_registry()
        registry = get_registry()

        coda_tools = registry.get_tools_by_module("coda")
        tool_names = {t.name for t in coda_tools}

        assert "coda_predict" in tool_names
        assert "coda_list_celltypes" in tool_names
        assert "coda_optimize" in tool_names


class TestCODAToolsCoreClass:
    """Tests for CODATools core class structure."""

    @pytest.mark.unit
    def test_coda_tools_class_exists(self):
        """CODATools class can be imported."""
        from agenticcre.tools.coda_tools import CODATools

        assert CODATools is not None

    @pytest.mark.unit
    def test_coda_tools_cell_types(self):
        """CODATools has correct CELL_TYPES constant."""
        from agenticcre.tools.coda_tools import CODATools

        assert CODATools.CELL_TYPES == ["K562", "HepG2", "SKNSH"]
        assert CODATools.ELEMENT_LENGTH == 200

    @pytest.mark.unit
    def test_coda_tools_mpra_flanks(self):
        """CODATools has MPRA flank sequences defined."""
        from agenticcre.tools.coda_tools import CODATools

        assert hasattr(CODATools, "MPRA_UPSTREAM")
        assert hasattr(CODATools, "MPRA_DOWNSTREAM")
        # MPRA flanks are ~185bp each (actual from boda2 protocol)
        assert len(CODATools.MPRA_UPSTREAM) > 100
        assert len(CODATools.MPRA_DOWNSTREAM) > 100

    @pytest.mark.unit
    def test_coda_tools_init_lazy_loading(self):
        """CODATools uses lazy loading for model."""
        from agenticcre.tools.coda_tools import CODATools

        # Should not load model on init
        tools = CODATools(
            artifact_path="/nonexistent/path.tar.gz",
            device="cpu"
        )

        # Model should be None until first use
        assert tools.model is None
        assert tools.flank_builder is None

    @pytest.mark.unit
    def test_coda_tools_list_celltypes_no_model(self):
        """list_celltypes doesn't require model to be loaded."""
        from agenticcre.tools.coda_tools import CODATools

        tools = CODATools(
            artifact_path="/nonexistent/path.tar.gz",
            device="cpu"
        )

        # Should work without loading model
        result = tools.list_celltypes()

        assert result["celltypes"] == ["K562", "HepG2", "SKNSH"]
        assert result["model"] == "Malinois (CODA)"
        assert result["species"] == "human"


class TestCODAToolsSDKWrapper:
    """Tests for SDK wrapper functions."""

    @pytest.mark.unit
    def test_generate_random_sequence(self):
        """generate_random_sequence creates valid DNA sequences."""
        from agenticcre.sdk.tools.coda_tools import generate_random_sequence

        seq = generate_random_sequence(200)

        assert len(seq) == 200
        assert all(c in "ATGC" for c in seq)

    @pytest.mark.unit
    def test_generate_random_sequence_custom_length(self):
        """generate_random_sequence respects custom length."""
        from agenticcre.sdk.tools.coda_tools import generate_random_sequence

        seq = generate_random_sequence(100)
        assert len(seq) == 100

        seq = generate_random_sequence(500)
        assert len(seq) == 500

    @pytest.mark.unit
    def test_reset_coda_tools_instance(self):
        """reset_coda_tools_instance clears singleton."""
        from agenticcre.sdk.tools.coda_tools import (
            reset_coda_tools_instance,
            _tools_instance
        )

        # Reset should not raise
        reset_coda_tools_instance()

        # After reset, instance should be cleared
        import agenticcre.sdk.tools.coda_tools as coda_module
        assert coda_module._tools_instance is None


class TestCODAToolsEdgeCases:
    """Tests for edge cases and error handling."""

    @pytest.mark.unit
    def test_invalid_celltype_in_optimize(self):
        """coda_optimize rejects invalid cell type before loading model."""
        from agenticcre.tools.coda_tools import CODATools

        tools = CODATools(
            artifact_path="/nonexistent/path.tar.gz",
            device="cpu"
        )

        # This should fail validation BEFORE trying to load model
        with pytest.raises(ValueError) as exc_info:
            tools.optimize_sequence(
                target_celltype="InvalidCellType",
                start_sequence="ATCG" * 50,
                n_steps=1
            )

        assert "Invalid target_celltype" in str(exc_info.value)

    @pytest.mark.unit
    def test_invalid_sequence_length_in_optimize(self):
        """coda_optimize validates sequence length before loading model."""
        from agenticcre.tools.coda_tools import CODATools

        tools = CODATools(
            artifact_path="/nonexistent/path.tar.gz",
            device="cpu"
        )

        # This should fail validation BEFORE trying to load model
        with pytest.raises(ValueError) as exc_info:
            tools.optimize_sequence(
                target_celltype="K562",
                start_sequence="ATCG" * 25,  # 100bp, not 200bp
                n_steps=1
            )

        assert "200bp" in str(exc_info.value)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
