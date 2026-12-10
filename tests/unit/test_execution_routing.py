"""
Unit tests for execution routing in execution.py.

Tests cover:
- ExecutionMode enum and behavior
- ExecutionRouter tool classification
- SLURM eligibility decisions
- ExecutionContext creation

These tests verify the correct routing of tools to SLURM or direct execution.
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add source to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from agenticcre.sdk.execution import (
    ExecutionMode,
    ExecutionRouter,
    ExecutionContext,
    SLURM_ELIGIBLE_TOOLS,
    LOCAL_ONLY_TOOLS,
    SLURM_TOOL_CONFIGS,
    create_execution_router,
)
from agenticcre.sdk.environment import NodeType


class TestExecutionMode:
    """Tests for ExecutionMode enum."""

    @pytest.mark.unit
    def test_execution_modes_exist(self):
        """All expected execution modes exist."""
        assert ExecutionMode.AUTO.value == "auto"
        assert ExecutionMode.SLURM.value == "slurm"
        assert ExecutionMode.DIRECT.value == "direct"

    @pytest.mark.unit
    def test_mode_from_string(self):
        """ExecutionMode can be created from string."""
        assert ExecutionMode("auto") == ExecutionMode.AUTO
        assert ExecutionMode("slurm") == ExecutionMode.SLURM
        assert ExecutionMode("direct") == ExecutionMode.DIRECT


class TestToolClassification:
    """Tests for tool classification (GPU vs CPU)."""

    @pytest.mark.unit
    def test_slurm_eligible_tools_require_gpu(self):
        """Every SLURM-eligible tool must declare GPU resources in its config.

        This invariant holds regardless of how many tools are added — it
        replaces the old exact-membership assertion that went stale whenever
        a new GPU tool was added to SLURM_ELIGIBLE_TOOLS.
        """
        for tool in SLURM_ELIGIBLE_TOOLS:
            config = SLURM_TOOL_CONFIGS.get(tool, {})
            assert config.get("gpus", 0) >= 1, (
                f"Tool '{tool}' is SLURM-eligible but has no GPU config. "
                f"Add it to SLURM_TOOL_CONFIGS with gpus >= 1."
            )

    @pytest.mark.unit
    def test_local_only_tools_are_cpu(self):
        """Local-only tools are CPU-only and fast."""
        # Verify some expected CPU tools
        assert "decima_list_celltypes" in LOCAL_ONLY_TOOLS
        assert "decima_filter_tasks" in LOCAL_ONLY_TOOLS
        assert "jaspar_scan" in LOCAL_ONLY_TOOLS
        assert "atlas_search" in LOCAL_ONLY_TOOLS

    @pytest.mark.unit
    def test_no_overlap_between_slurm_and_local(self):
        """GPU and CPU tool sets should not overlap."""
        overlap = SLURM_ELIGIBLE_TOOLS & LOCAL_ONLY_TOOLS
        assert len(overlap) == 0, f"Unexpected overlap: {overlap}"

    @pytest.mark.unit
    def test_slurm_configs_exist_for_gpu_tools(self):
        """SLURM configurations exist for all GPU tools."""
        for tool in SLURM_ELIGIBLE_TOOLS:
            assert tool in SLURM_TOOL_CONFIGS, f"Missing SLURM config for {tool}"

    @pytest.mark.unit
    def test_slurm_configs_have_required_fields(self):
        """SLURM configurations have all required fields."""
        required_fields = ["partition", "gpus", "memory", "time", "cpus_per_task"]

        for tool, config in SLURM_TOOL_CONFIGS.items():
            for field in required_fields:
                assert field in config, f"Missing {field} in {tool} config"


class TestExecutionRouter:
    """Tests for ExecutionRouter class."""

    @pytest.fixture
    def mock_environment(self):
        """Mock environment detection."""
        with patch("agenticcre.sdk.execution.detect_node_type") as mock_detect, \
             patch("agenticcre.sdk.execution.is_slurm_available") as mock_slurm:
            yield mock_detect, mock_slurm

    @pytest.mark.unit
    def test_router_creation_default_mode(self, mock_environment):
        """Router can be created with default mode."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.COMPUTE
        mock_slurm.return_value = True

        router = ExecutionRouter()

        assert router.mode == ExecutionMode.AUTO

    @pytest.mark.unit
    def test_router_creation_with_mode(self, mock_environment):
        """Router respects specified mode."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.COMPUTE
        mock_slurm.return_value = True

        router = ExecutionRouter(mode=ExecutionMode.DIRECT)

        assert router.mode == ExecutionMode.DIRECT

    @pytest.mark.unit
    def test_is_slurm_eligible(self, mock_environment):
        """is_slurm_eligible correctly identifies GPU tools."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.COMPUTE
        mock_slurm.return_value = True

        router = ExecutionRouter()

        # GPU tools are SLURM eligible
        assert router.is_slurm_eligible("decima_optimize") is True
        assert router.is_slurm_eligible("decima_predict") is True

        # CPU tools are not SLURM eligible
        assert router.is_slurm_eligible("decima_filter_tasks") is False
        assert router.is_slurm_eligible("jaspar_scan") is False

    @pytest.mark.unit
    def test_is_local_only(self, mock_environment):
        """is_local_only correctly identifies CPU tools."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.COMPUTE
        mock_slurm.return_value = True

        router = ExecutionRouter()

        # CPU tools are local only
        assert router.is_local_only("decima_filter_tasks") is True
        assert router.is_local_only("jaspar_scan") is True

        # GPU tools are not local only
        assert router.is_local_only("decima_optimize") is False

    @pytest.mark.unit
    def test_direct_mode_never_uses_slurm(self, mock_environment):
        """DIRECT mode never uses SLURM, even for GPU tools."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.LOGIN  # Would normally trigger SLURM
        mock_slurm.return_value = True

        router = ExecutionRouter(mode=ExecutionMode.DIRECT)

        # GPU tool should not use SLURM in DIRECT mode
        assert router.should_use_slurm_for_tool("decima_optimize") is False

    @pytest.mark.unit
    def test_slurm_mode_requires_slurm_available(self, mock_environment):
        """SLURM mode raises error if SLURM not available."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.LOGIN
        mock_slurm.return_value = False  # SLURM not available

        router = ExecutionRouter(mode=ExecutionMode.SLURM)

        with pytest.raises(RuntimeError, match="SLURM is not available"):
            router.should_use_slurm_for_tool("decima_optimize")

    @pytest.mark.unit
    def test_auto_mode_on_compute_node(self, mock_environment):
        """AUTO mode on compute node runs directly."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.COMPUTE
        mock_slurm.return_value = True

        router = ExecutionRouter(mode=ExecutionMode.AUTO)

        # Even GPU tools run directly on compute node
        assert router.should_use_slurm_for_tool("decima_optimize") is False

    @pytest.mark.unit
    def test_auto_mode_on_login_node(self, mock_environment):
        """AUTO mode on login node uses SLURM for GPU tools."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.LOGIN
        mock_slurm.return_value = True

        router = ExecutionRouter(mode=ExecutionMode.AUTO)

        # GPU tools should use SLURM on login node
        assert router.should_use_slurm_for_tool("decima_optimize") is True

        # CPU tools still run directly
        assert router.should_use_slurm_for_tool("decima_filter_tasks") is False

    @pytest.mark.unit
    def test_local_tools_never_use_slurm(self, mock_environment):
        """Local-only tools never use SLURM, regardless of mode."""
        mock_detect, mock_slurm = mock_environment
        mock_detect.return_value = NodeType.LOGIN
        mock_slurm.return_value = True

        # Even in SLURM mode
        router = ExecutionRouter(mode=ExecutionMode.SLURM)

        assert router.should_use_slurm_for_tool("decima_filter_tasks") is False
        assert router.should_use_slurm_for_tool("jaspar_scan") is False


class TestExecutionContext:
    """Tests for ExecutionContext dataclass."""

    @pytest.mark.unit
    def test_context_creation(self):
        """ExecutionContext can be created."""
        ctx = ExecutionContext(
            tool_name="decima_optimize",
            tool_input={"target_celltype": "myotome"},
        )

        assert ctx.tool_name == "decima_optimize"
        assert ctx.tool_input == {"target_celltype": "myotome"}
        assert ctx.mode == ExecutionMode.AUTO  # default
        assert ctx.use_slurm is False  # default

    @pytest.mark.unit
    def test_context_with_slurm_config(self):
        """ExecutionContext can include SLURM config."""
        ctx = ExecutionContext(
            tool_name="decima_optimize",
            tool_input={"target_celltype": "myotome"},
            use_slurm=True,
            slurm_config={"partition": "gpu", "gpus": 1},
        )

        assert ctx.use_slurm is True
        assert ctx.slurm_config["partition"] == "gpu"


class TestCreateExecutionRouter:
    """Tests for create_execution_router factory function."""

    @pytest.mark.unit
    def test_factory_creates_router(self):
        """Factory function creates ExecutionRouter."""
        with patch("agenticcre.sdk.execution.detect_node_type") as mock_detect, \
             patch("agenticcre.sdk.execution.is_slurm_available") as mock_slurm:
            mock_detect.return_value = NodeType.COMPUTE
            mock_slurm.return_value = True

            router = create_execution_router(mode="direct")

            assert isinstance(router, ExecutionRouter)
            assert router.mode == ExecutionMode.DIRECT

    @pytest.mark.unit
    def test_factory_handles_mode_strings(self):
        """Factory converts mode strings to enums."""
        with patch("agenticcre.sdk.execution.detect_node_type") as mock_detect, \
             patch("agenticcre.sdk.execution.is_slurm_available") as mock_slurm:
            mock_detect.return_value = NodeType.COMPUTE
            mock_slurm.return_value = True

            router_auto = create_execution_router(mode="auto")
            router_slurm = create_execution_router(mode="slurm")
            router_direct = create_execution_router(mode="direct")

            assert router_auto.mode == ExecutionMode.AUTO
            assert router_slurm.mode == ExecutionMode.SLURM
            assert router_direct.mode == ExecutionMode.DIRECT


class TestGetSlurmConfig:
    """Tests for SLURM configuration retrieval."""

    @pytest.fixture
    def router(self):
        """Create a router for testing."""
        with patch("agenticcre.sdk.execution.detect_node_type") as mock_detect, \
             patch("agenticcre.sdk.execution.is_slurm_available") as mock_slurm:
            mock_detect.return_value = NodeType.COMPUTE
            mock_slurm.return_value = True
            return ExecutionRouter()

    @pytest.mark.unit
    def test_get_config_for_known_tool(self, router):
        """Get SLURM config for known GPU tool."""
        config = router.get_slurm_config("decima_optimize")

        assert config["partition"] == "gpu"
        assert config["gpus"] == 1
        assert "memory" in config
        assert "time" in config

    @pytest.mark.unit
    def test_get_config_for_unknown_tool(self, router):
        """Unknown tools get default SLURM config."""
        config = router.get_slurm_config("unknown_tool")

        # Should return defaults
        assert config["partition"] == "gpu"
        assert config["gpus"] == 1

    @pytest.mark.unit
    def test_config_varies_by_tool(self, router):
        """Different tools may have different configs."""
        optimize_config = router.get_slurm_config("decima_optimize")
        predict_config = router.get_slurm_config("decima_predict")

        # Predict is typically faster, may have different time/memory
        assert optimize_config["time"] != predict_config["time"] or \
               optimize_config["memory"] != predict_config["memory"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
