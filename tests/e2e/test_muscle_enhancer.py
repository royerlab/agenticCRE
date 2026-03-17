"""
End-to-end test for muscle enhancer design using AgenticCREAgent (SDK-native).

This test runs the full agent workflow with real GPU and Claude API.
It should be run as a SLURM job with GPU access.

Run locally (requires GPU):
    TEST_MODE=full pytest tests/e2e/test_muscle_enhancer.py -v

Run via SLURM:
    sbatch tests/run_e2e_slurm.sh
"""

import asyncio
import pytest
import sys
import os
from pathlib import Path

# Add source to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))


@pytest.mark.e2e
@pytest.mark.gpu
@pytest.mark.slow
class TestMuscleEnhancerDesign:
    """End-to-end tests for muscle enhancer design workflow."""

    @pytest.fixture(autouse=True)
    def check_environment(self):
        """Ensure we have necessary resources for E2E tests."""
        # Check for API key
        if not os.environ.get("ANTHROPIC_API_KEY"):
            pytest.skip("ANTHROPIC_API_KEY not set")

        # Check for GPU (basic check)
        try:
            import torch
            if not torch.cuda.is_available():
                pytest.skip("CUDA not available")
        except ImportError:
            pytest.skip("PyTorch not installed")

    def test_design_myotome_enhancer_16hpf(self):
        """
        Design a myotome-specific enhancer at 16hpf.

        This is the canonical test case for the agenticCRE system.
        Expected runtime: 10-30 minutes depending on GPU and optimization iterations.
        """
        from agenticcre.agent import AgenticCREAgent

        result = asyncio.run(AgenticCREAgent.run(
            "Design a muscle-specific enhancer targeting myotome cells at 16hpf. "
            "Optimize for high specificity, avoiding brain and heart expression. "
            "Use decima_optimize with max_iterations=10.",
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=15,
            log_dir="/tmp/agenticcre_e2e_logs",
        ))

        # Basic success checks
        assert result.status in ("designed", "completed"), f"Design failed: status={result.status}"
        assert result.designed_sequence is not None, "No sequence designed"
        assert len(result.designed_sequence) >= 200, "Sequence too short"

        # Check that tools were called
        tool_names = [tc.get("tool_name") for tc in result.tool_calls]
        assert any("decima" in (t or "") for t in tool_names), "No decima tools called"
        assert any("optimize" in (t or "") for t in tool_names), "Optimize not called"

        # Check reasoning trace
        assert len(result.reasoning_trace) >= 1 or (result.reasoning and len(result.reasoning.steps) >= 1), \
            "No reasoning trace"

        # Print summary for manual inspection
        print("\n" + "=" * 70)
        print("E2E TEST RESULTS")
        print("=" * 70)
        print(result.summary())
        if result.reasoning:
            print("\n" + result.reasoning.summary())

    def test_design_with_validation(self):
        """
        Design and validate an enhancer.

        This test includes the validation step to verify the designed sequence.
        """
        from agenticcre.agent import AgenticCREAgent

        result = asyncio.run(AgenticCREAgent.run(
            "Design a muscle-specific enhancer for myotome at 16hpf, "
            "then validate the design by predicting its activity across all cell types.",
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=20,
            log_dir="/tmp/agenticcre_e2e_logs",
        ))

        assert result.status in ("designed", "completed"), f"Design failed: status={result.status}"
        assert result.designed_sequence is not None

        # Check that validation prediction was done
        tool_names = [tc.get("tool_name") for tc in result.tool_calls]
        predict_calls = [tc for tc in result.tool_calls if tc.get("tool_name") == "decima_predict"]
        assert len(predict_calls) >= 1, "Validation prediction not performed"

    def test_list_celltypes_basic(self):
        """
        Test basic cell type listing (quick sanity check).

        This is a fast CPU-only operation to verify basic connectivity.
        Runs through the full AgenticCREAgent stack (SDK → MCP → decima_list_celltypes).
        """
        from agenticcre.agent import AgenticCREAgent

        result = asyncio.run(AgenticCREAgent.run(
            "List the available cell types at 16hpf. Just call decima_list_celltypes and report the count.",
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=5,
            log_dir="/tmp/agenticcre_e2e_logs",
        ))

        # Should complete without error
        assert result.status != "error", f"Agent errored: {result.status}"

        # Should have called decima_list_celltypes
        tool_names = [tc.get("tool_name") for tc in result.tool_calls]
        assert any("list_celltypes" in (t or "") for t in tool_names), \
            f"decima_list_celltypes not called. Tools used: {tool_names}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
