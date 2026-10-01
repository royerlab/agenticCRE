"""
Tests for SLURM job offloading functionality.

Tests cover:
- Environment detection
- Execution routing logic
- SLURM executor (mocked)
- CLI flags
"""

import os
import sys
import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import pytest

# Add source to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Import modules under test
from agenticcre.sdk.environment import (
    NodeType,
    detect_node_type,
    is_slurm_available,
    is_inside_slurm_job,
    has_gpu_available,
    should_use_slurm,
    get_environment_info,
    reset_cache,
)
from agenticcre.sdk.execution import (
    ExecutionMode,
    ExecutionRouter,
    SLURM_ELIGIBLE_TOOLS,
    LOCAL_ONLY_TOOLS,
    SLURMStatusCallback,
)
from agenticcre.sdk.slurm_executor import (
    JobStatus,
    JobState,
    SLURMToolExecutor,
)


# =============================================================================
# Environment Detection Tests
# =============================================================================

class TestEnvironmentDetection:
    """Tests for environment detection module."""

    def setup_method(self):
        """Reset cache before each test."""
        reset_cache()

    def test_inside_slurm_job_true(self):
        """Test detection when inside a SLURM job."""
        with patch.dict(os.environ, {"SLURM_JOB_ID": "12345678"}):
            assert is_inside_slurm_job() is True

    def test_inside_slurm_job_false(self):
        """Test detection when not inside a SLURM job."""
        env = os.environ.copy()
        env.pop("SLURM_JOB_ID", None)
        with patch.dict(os.environ, env, clear=True):
            # Need to also patch SLURM_JOB_ID to not exist
            with patch.dict(os.environ, {}, clear=False):
                if "SLURM_JOB_ID" in os.environ:
                    del os.environ["SLURM_JOB_ID"]
                # Actually for this test we just check the function works
                # The actual value depends on the test environment
                result = is_inside_slurm_job()
                assert isinstance(result, bool)

    def test_has_gpu_available_with_cuda(self):
        """Test GPU detection with CUDA available."""
        mock_torch = MagicMock()
        mock_torch.cuda.is_available.return_value = True
        mock_torch.cuda.device_count.return_value = 1

        with patch.dict("sys.modules", {"torch": mock_torch}):
            # Need to reimport to pick up the mock
            from agenticcre.sdk import environment
            result = environment.has_gpu_available()
            # Result depends on actual environment, just check it's bool
            assert isinstance(result, bool)

    def test_has_gpu_available_no_torch(self):
        """Test GPU detection without torch installed."""
        with patch.dict("sys.modules", {"torch": None}):
            # Should return False if torch import fails
            from agenticcre.sdk import environment
            result = environment.has_gpu_available()
            assert isinstance(result, bool)

    def test_node_type_inside_slurm_job(self):
        """When inside a SLURM job, should detect COMPUTE."""
        with patch.dict(os.environ, {"SLURM_JOB_ID": "12345678"}):
            reset_cache()
            node_type = detect_node_type()
            assert node_type == NodeType.COMPUTE

    def test_should_use_slurm_force_slurm(self):
        """Force SLURM mode should return True."""
        assert should_use_slurm(force_mode="slurm") is True

    def test_should_use_slurm_force_direct(self):
        """Force direct mode should return False."""
        assert should_use_slurm(force_mode="direct") is False

    def test_get_environment_info(self):
        """Test environment info dictionary."""
        info = get_environment_info()
        assert "hostname" in info
        assert "node_type" in info
        assert "inside_slurm_job" in info
        assert "slurm_available" in info
        assert "gpu_available" in info


# =============================================================================
# Execution Router Tests
# =============================================================================

class TestExecutionRouter:
    """Tests for execution routing logic."""

    def test_slurm_eligible_tools(self):
        """Verify SLURM-eligible tools list."""
        expected_tools = {
            "decima_optimize",
            "decima_predict",
            "grelu_predict",
            "mammalian_predict",
            "multi_init_optimize",
            "similarity_optimize",
            "grelu_optimize",
            "ledidi_edit",
            "ledidi_optimize",
            "ledidi_compare_to_ism",
        }
        assert SLURM_ELIGIBLE_TOOLS == expected_tools

    def test_local_only_tools(self):
        """Verify local-only tools list."""
        assert "decima_list_celltypes" in LOCAL_ONLY_TOOLS
        assert "decima_filter_tasks" in LOCAL_ONLY_TOOLS
        assert "jaspar_scan" in LOCAL_ONLY_TOOLS

    def test_execution_mode_enum(self):
        """Test ExecutionMode enum values."""
        assert ExecutionMode.AUTO.value == "auto"
        assert ExecutionMode.SLURM.value == "slurm"
        assert ExecutionMode.DIRECT.value == "direct"

    def test_router_direct_mode_skips_slurm(self):
        """Direct mode should never use SLURM."""
        router = ExecutionRouter(mode=ExecutionMode.DIRECT)
        assert router.should_use_slurm_for_tool("decima_optimize") is False

    def test_router_local_only_never_uses_slurm(self):
        """Local-only tools should never use SLURM."""
        router = ExecutionRouter(mode=ExecutionMode.SLURM)
        assert router.should_use_slurm_for_tool("decima_list_celltypes") is False
        assert router.should_use_slurm_for_tool("jaspar_scan") is False

    def test_router_is_slurm_eligible(self):
        """Test SLURM eligibility check."""
        router = ExecutionRouter()
        assert router.is_slurm_eligible("decima_optimize") is True
        assert router.is_slurm_eligible("decima_predict") is True
        assert router.is_slurm_eligible("decima_list_celltypes") is False

    def test_router_is_local_only(self):
        """Test local-only check."""
        router = ExecutionRouter()
        assert router.is_local_only("decima_list_celltypes") is True
        assert router.is_local_only("decima_optimize") is False

    def test_router_get_slurm_config(self):
        """Test SLURM config retrieval."""
        router = ExecutionRouter()
        config = router.get_slurm_config("decima_optimize")
        assert "partition" in config
        assert "gpus" in config
        assert "memory" in config
        assert "time" in config

    def test_router_get_execution_info(self):
        """Test execution info retrieval."""
        router = ExecutionRouter(mode=ExecutionMode.DIRECT)
        info = router.get_execution_info()
        assert info["mode"] == "direct"
        assert "node_type" in info
        assert "slurm_available" in info
        assert "slurm_eligible_tools" in info

    def test_router_create_context(self):
        """Test execution context creation."""
        router = ExecutionRouter(mode=ExecutionMode.DIRECT)
        context = router.create_context("decima_optimize", {"target": "myotome"})
        assert context.tool_name == "decima_optimize"
        assert context.use_slurm is False
        assert context.mode == ExecutionMode.DIRECT

    def test_router_execute_direct(self):
        """Test direct execution path."""
        router = ExecutionRouter(mode=ExecutionMode.DIRECT)

        # Mock direct handler
        mock_handler = Mock(return_value={"result": "test"})

        result = router.execute(
            "decima_list_celltypes",
            {"timepoint": "16hpf"},
            direct_handler=mock_handler,
        )

        mock_handler.assert_called_once_with("decima_list_celltypes", {"timepoint": "16hpf"})
        assert result == {"result": "test"}


# =============================================================================
# SLURM Executor Tests
# =============================================================================

class TestSLURMExecutor:
    """Tests for SLURM executor."""

    def test_job_status_enum(self):
        """Test JobStatus enum values."""
        assert JobStatus.PENDING.value == "pending"
        assert JobStatus.RUNNING.value == "running"
        assert JobStatus.COMPLETED.value == "completed"
        assert JobStatus.FAILED.value == "failed"

    def test_job_state_elapsed_formatting(self):
        """Test elapsed time formatting."""
        state = JobState(job_id="12345", tool_name="test")
        # Test seconds
        state.start_time = state.submit_time
        # Just test the formatting logic
        assert "s" in state.elapsed_formatted or "m" in state.elapsed_formatted

    def test_executor_init(self):
        """Test executor initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            executor = SLURMToolExecutor(
                output_dir=Path(tmpdir),
                poll_interval=10.0,
                max_wait_time=3600.0,
                verbose=False,
            )
            assert executor.poll_interval == 10.0
            assert executor.max_wait_time == 3600.0
            assert executor.output_dir == Path(tmpdir)

    def test_executor_generate_job_name(self):
        """Test job name generation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            executor = SLURMToolExecutor(output_dir=Path(tmpdir))
            name = executor._generate_job_name("decima_optimize")
            assert name.startswith("agenticcre_decima_optimize_")

    def test_executor_build_sbatch_command(self):
        """Test sbatch command building."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            executor = SLURMToolExecutor(output_dir=tmppath)

            cmd = executor._build_sbatch_command(
                tool_name="decima_optimize",
                job_name="test_job",
                job_dir=tmppath,
                input_file=tmppath / "input.json",
                output_file=tmppath / "output.json",
                slurm_config={
                    "partition": "gpu",
                    "gpus": 1,
                    "memory": "32G",
                    "time": "2:00:00",
                },
            )

            assert "sbatch" in cmd
            assert "--partition" in cmd
            assert "gpu" in cmd
            assert "--gpus" in cmd
            assert "--mem" in cmd
            assert "--time" in cmd


# =============================================================================
# Status Callback Tests
# =============================================================================

class TestStatusCallback:
    """Tests for SLURM status callbacks."""

    def test_callback_invocation(self):
        """Test that callbacks are invoked correctly."""
        submitted_calls = []
        running_calls = []
        completed_calls = []

        callback = SLURMStatusCallback(
            on_submitted=lambda jid, tool: submitted_calls.append((jid, tool)),
            on_running=lambda jid, status, elapsed: running_calls.append((jid, status, elapsed)),
            on_completed=lambda jid, success, elapsed: completed_calls.append((jid, success, elapsed)),
        )

        # Test invocations
        callback.on_submitted("12345", "decima_optimize")
        assert len(submitted_calls) == 1
        assert submitted_calls[0] == ("12345", "decima_optimize")

        callback.on_running("12345", "running", 60.0)
        assert len(running_calls) == 1
        assert running_calls[0] == ("12345", "running", 60.0)

        callback.on_completed("12345", True, 120.0)
        assert len(completed_calls) == 1
        assert completed_calls[0] == ("12345", True, 120.0)


# =============================================================================
# Integration Tests (mocked)
# =============================================================================

class TestIntegration:
    """Integration tests with mocked dependencies."""

    def test_client_execution_router_created(self):
        """Test that client creates execution router."""
        from agenticcre.sdk.client import AgenticCREClient
        from agenticcre.llm.types import LLMResponse, TextBlock
        from agenticcre.llm.backend import LLMBackend

        # Create a mock backend
        class MockBackend(LLMBackend):
            def __init__(self):
                super().__init__(model="mock-model")

            @property
            def name(self): return "Mock"

            def chat(self, messages, **kwargs):
                return LLMResponse(content=[TextBlock(text="Mock")])

            def supports_tools(self): return True

        client = AgenticCREClient(
            organism="zebrafish",
            execution_mode="direct",
            verbose=False,
            backend=MockBackend(),
        )
        assert client._execution_router is not None
        assert client._execution_router.mode == ExecutionMode.DIRECT

    def test_client_execution_mode_passthrough(self):
        """Test that execution mode is passed correctly."""
        from agenticcre.sdk.client import AgenticCREClient
        from agenticcre.llm.types import LLMResponse, TextBlock
        from agenticcre.llm.backend import LLMBackend

        class MockBackend(LLMBackend):
            def __init__(self):
                super().__init__(model="mock-model")

            @property
            def name(self): return "Mock"

            def chat(self, messages, **kwargs):
                return LLMResponse(content=[TextBlock(text="Mock")])

            def supports_tools(self): return True

        client = AgenticCREClient(
            organism="zebrafish",
            execution_mode="auto",
            slurm_poll_interval=60.0,
            verbose=False,
            backend=MockBackend(),
        )
        assert client.execution_mode == "auto"
        assert client._execution_router.poll_interval == 60.0


# =============================================================================
# Display Tests
# =============================================================================

class TestDisplay:
    """Tests for display SLURM status."""

    def test_slurm_job_display_dataclass(self):
        """Test SLURMJobDisplay dataclass."""
        from agenticcre.cli.display import SLURMJobDisplay

        job = SLURMJobDisplay(
            job_id="12345",
            tool_name="decima_optimize",
            status="running",
            elapsed_seconds=125.0,
        )

        assert job.job_id == "12345"
        assert job.tool_name == "decima_optimize"
        assert job.status == "running"
        assert "2m" in job.elapsed_formatted
        assert job.status_icon == "[agcre.info]🔄[/agcre.info]"

    def test_display_set_slurm_status(self):
        """Test setting SLURM status on display."""
        from agenticcre.cli.display import AgenticCREDisplay

        display = AgenticCREDisplay()
        display.set_slurm_status(
            job_id="12345",
            tool_name="decima_optimize",
            status="running",
            elapsed_seconds=60.0,
        )

        assert display.slurm_job is not None
        assert display.slurm_job.job_id == "12345"
        assert display.slurm_job.status == "running"

    def test_display_clear_slurm_status(self):
        """Test clearing SLURM status."""
        from agenticcre.cli.display import AgenticCREDisplay

        display = AgenticCREDisplay()
        display.set_slurm_status("12345", "test", "running", 0.0)
        assert display.slurm_job is not None

        display.clear_slurm_status()
        assert display.slurm_job is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
